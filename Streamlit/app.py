import os
from datetime import date, timedelta

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from ai_assistant import answer_business_question, check_gemini

load_dotenv()

# -------------------------------------------------------------------
# Page configuration and styling
# -------------------------------------------------------------------
st.set_page_config(
    page_title="Funnel-to-Revenue Analytics",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""<style>.block-container {padding-top: 1.4rem; padding-bottom: 2rem;} [data-testid="stMetric"] 
        {background-color: #f7f9fc !important; border: 1px solid #dbe3ef; padding: 18px 16px; border-radius: 12px; min-height: 110px;}
        [data-testid="stMetricLabel"], [data-testid="stMetricLabel"] p {color: #475569 !important; font-weight: 600 !important;}
        [data-testid="stMetricValue"], [data-testid="stMetricValue"] div {color: #111827 !important; font-weight: 700 !important;}
        [data-testid="stMetricDelta"] {color: #475569 !important;}.section-note {color: #64748b;font-size: 0.88rem;}

    /* Show normal pointer on dropdown controls */
    [data-testid="stSelectbox"], [data-testid="stSelectbox"] *, [data-baseweb="select"], [data-baseweb="select"] * {cursor: pointer !important;}

    /* Keep text cursor inside actual text inputs */
    input, textarea {cursor: text !important;}

    /* Hide + and - buttons from all number inputs */
    [data-testid="stNumberInput"] button {display: none !important;}

</style>
""", unsafe_allow_html=True)

st.title("AI-Powered Funnel-to-Revenue Analytics Platform")

# -------------------------------------------------------------------
# Database connection
# -------------------------------------------------------------------
def get_setting(name: str, default: str | None = None):
    """Read configuration from Streamlit secrets first, then local environment."""
    try:
        value = st.secrets.get(name)
        if value:
            return str(value)
    except (AttributeError, KeyError, FileNotFoundError):
        pass
    return os.getenv(name, default)


DATABASE_URL = get_setting("DATABASE_URL")

@st.cache_resource
def get_engine(database_url: str):
    return create_engine(database_url, pool_pre_ping=True, pool_recycle=1800)

def query_df(sql: str, params: dict | None = None) -> pd.DataFrame:
    """Run a read-only analytical query and return a DataFrame."""
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is missing. Add it to Streamlit Cloud → App settings → Secrets, or to your local .env file.")
    engine = get_engine(DATABASE_URL)
    with engine.connect() as conn:
        return pd.read_sql_query(text(sql), conn, params=params or {})

def scalar(sql: str, params: dict | None = None, default=0):
    df = query_df(sql, params)
    if df.empty or df.iloc[0, 0] is None:
        return default
    return df.iloc[0, 0]

# -------------------------------------------------------------------
# Reusable multiselect popover filter
# -------------------------------------------------------------------
def _sync_select_all(state_key, all_key, option_keys, options):
    """Callback for the Select All checkbox."""
    if st.session_state[all_key]:
        st.session_state[state_key] = list(options)
    else:
        st.session_state[state_key] = []
    for option_key in option_keys:
        st.session_state[option_key] = st.session_state[all_key]


def _sync_individual_selection(state_key, all_key, option_keys, options, changed_key):
    """Callback for an individual option checkbox."""
    selected = [
        option for option, option_key in zip(options, option_keys)
        if st.session_state.get(option_key, False)
    ]

    # If the last individual option is unchecked, restore Select All.
    if not selected and options:
        selected = list(options)
        for option_key in option_keys:
            st.session_state[option_key] = True

    st.session_state[state_key] = selected
    st.session_state[all_key] = bool(options) and len(selected) == len(options)


def multi_select_filter(label: str, options: list, key: str) -> list:
    """Checkbox dropdown with Select All and a compact selection summary."""
    options = list(options)
    state_key = f"{key}_selected"
    all_key = f"{key}_select_all"
    option_keys = [f"{key}_option_{i}" for i in range(len(options))]

    if state_key not in st.session_state:
        st.session_state[state_key] = options.copy()

    # Remove stale values if the available options have changed.
    st.session_state[state_key] = [
        option for option in st.session_state[state_key] if option in options
    ]
    selected = st.session_state[state_key]

    # Keep checkbox widget state aligned with the saved selection and current options.
    st.session_state[all_key] = bool(options) and len(selected) == len(options)
    for option, option_key in zip(options, option_keys):
        st.session_state[option_key] = option in selected

    if not options or len(selected) == len(options):
        summary = "Select All"
    elif len(selected) == 1:
        summary = str(selected[0])
    elif len(selected) > 1:
        summary = "Multiple Selection"
    else:
        summary = "Select All"

    with st.popover(f"{label}: {summary}", use_container_width=True):
        st.checkbox(
            "Select All",
            key=all_key,
            on_change=_sync_select_all,
            args=(state_key, all_key, option_keys, options),
        )
        for option, option_key in zip(options, option_keys):
            st.checkbox(
                str(option),
                key=option_key,
                on_change=_sync_individual_selection,
                args=(state_key, all_key, option_keys, options, option_key),
            )

    return list(st.session_state[state_key])


# -------------------------------------------------------------------
# Shared filter helpers
# -------------------------------------------------------------------
def get_filter_values():
    states = query_df("""SELECT DISTINCT customer_state FROM customers WHERE customer_state IS NOT NULL ORDER BY customer_state""")
    categories = query_df("""SELECT DISTINCT LOWER(product_category_name_english) AS product_category_name_english FROM product_category_name_translation
        WHERE product_category_name_english IS NOT NULL ORDER BY product_category_name_english""")
    return states, categories

def build_order_conditions(
    start_date: date,
    end_date: date,
    state=None,
    category=None,
    order_alias: str = "o",
    years=None,
):
    conditions = [
        f"{order_alias}.order_purchase_timestamp >= :start_ts",
        f"{order_alias}.order_purchase_timestamp < :end_ts",
    ]
    params = {
        "start_ts": pd.Timestamp(start_date),
        "end_ts": pd.Timestamp(end_date) + pd.Timedelta(days=1),
    }

    if years is not None:
        if not years:
            conditions.append("1 = 0")
        else:
            conditions.append(f"EXTRACT(YEAR FROM {order_alias}.order_purchase_timestamp)::INTEGER = ANY(:selected_years)")
            params["selected_years"] = [int(year) for year in years]

    if isinstance(state, (list, tuple, set)):
        state_values = list(state)
        if not state_values:
            conditions.append("1 = 0")
        else:
            conditions.append(f"""EXISTS (
                SELECT 1 FROM customers cf
                WHERE cf.customer_id = {order_alias}.customer_id
                  AND cf.customer_state = ANY(:customer_states)
            )""")
            params["customer_states"] = state_values
    elif state and state != "All":
        conditions.append(f"""EXISTS (
            SELECT 1 FROM customers cf
            WHERE cf.customer_id = {order_alias}.customer_id
              AND cf.customer_state = :customer_state
        )""")
        params["customer_state"] = state

    if isinstance(category, (list, tuple, set)):
        category_values = list(category)
        if not category_values:
            conditions.append("1 = 0")
        else:
            conditions.append(f"""EXISTS (
                SELECT 1 FROM order_items oif
                JOIN products pf ON pf.product_id = oif.product_id
                JOIN product_category_name_translation pctf
                  ON pctf.product_category_name = pf.product_category_name
                WHERE oif.order_id = {order_alias}.order_id
                  AND LOWER(TRIM(pctf.product_category_name_english)) = ANY(:categories)
            )""")
            params["categories"] = [str(value).lower() for value in category_values]
    elif category and category != "All":
        conditions.append(f"""EXISTS (
            SELECT 1 FROM order_items oif
            JOIN products pf ON pf.product_id = oif.product_id
            JOIN product_category_name_translation pctf
              ON pctf.product_category_name = pf.product_category_name
            WHERE oif.order_id = {order_alias}.order_id
              AND LOWER(TRIM(pctf.product_category_name_english)) = :category
        )""")
        params["category"] = str(category).lower()

    return " AND ".join(conditions), params


def filtered_query(sql_template, start_date, end_date, state, category, years=None):
    where_sql, params = build_order_conditions(
        start_date, end_date, state, category, years=years
    )
    return query_df(sql_template.format(where_clause=where_sql), params)


def money(value):
    try:
        return f"₹{float(value):,.0f}"
    except (TypeError, ValueError):
        return "₹0"

def pct(value):
    try:
        return f"{float(value):.1f}%"
    except (TypeError, ValueError):
        return "0.0%"

def show_empty(df, message="No data available for the selected filters."):
    if df.empty:
        st.info(message)
        return True
    return False

# -------------------------------------------------------------------
# Sidebar: navigation and global filters
# -------------------------------------------------------------------
dashboard_pages = ["Overview", "Funnel", "Customers", "Products", "Operations"]

with st.sidebar:
    st.header("📈 E-Commerce Analytics")
    main_section = st.radio("Workspace", ["Business Dashboard", "AI Business Assistant"], index=0,)

    if main_section == "Business Dashboard":
        dashboard_page = st.selectbox("Dashboard section", dashboard_pages, index=0)
    else:
        dashboard_page = None

    # ---------------------------------------------------------------
    # PAGE-SPECIFIC FILTERS
    # ---------------------------------------------------------------
    selected_state = None
    selected_category = None
    selected_year = None
    selected_review_score = None
    selected_delivery_status = None
    selected_seller_state = None
    selected_day = None
    selected_main_category = None
    selected_country = None

    # Load filter options only for the selected dashboard page
    if main_section == "Business Dashboard":
        st.divider()
        st.subheader("Filters")

        if dashboard_page in ["Overview", "Customers", "Products", "Operations"]:
            years_df = query_df("""SELECT DISTINCT EXTRACT(YEAR FROM order_purchase_timestamp)::INTEGER AS year FROM orders ORDER BY year DESC""")
            year_options = years_df["year"].astype(str).tolist()
            selected_year = multi_select_filter("Year", year_options, key="olist_year")

        if dashboard_page in ["Overview", "Customers", "Products"]:
            state_df, category_df = get_filter_values()
            state_options = state_df["customer_state"].dropna().tolist()
            selected_state = multi_select_filter("Customer State", state_options, key="customer_state_filter")

        if dashboard_page == "Overview":
            category_options = category_df["product_category_name_english"].dropna().tolist()
            selected_category = multi_select_filter("Product Category", category_options, key="product_category_filter")

        if dashboard_page == "Customers":
            review_df = query_df("""SELECT DISTINCT review_score FROM order_reviews WHERE review_score IS NOT NULL ORDER BY review_score""")
            review_options = review_df["review_score"].astype(int).tolist()
            selected_review_score = multi_select_filter("Review Score", review_options, key="review_score_filter")

        if dashboard_page == "Funnel":
            day_df = query_df("""SELECT day_of_week FROM clickstream WHERE day_of_week IS NOT NULL GROUP BY day_of_week
                ORDER BY CASE day_of_week WHEN 'Monday' THEN 1 WHEN 'Tuesday' THEN 2 WHEN 'Wednesday' THEN 3 WHEN 'Thursday' THEN 4
                WHEN 'Friday' THEN 5 WHEN 'Saturday' THEN 6 WHEN 'Sunday' THEN 7 END""")

            main_category_df = query_df("""SELECT DISTINCT page_1_main_category FROM clickstream WHERE page_1_main_category IS NOT NULL ORDER BY page_1_main_category""")
            country_df = query_df("""SELECT DISTINCT country FROM clickstream WHERE country IS NOT NULL ORDER BY country""")
            selected_day = multi_select_filter("Day of Week", day_df["day_of_week"].tolist(), key="funnel_day")
            selected_main_category = multi_select_filter("Main Category", main_category_df["page_1_main_category"].tolist(), key="funnel_category")
            selected_country = multi_select_filter("Country", country_df["country"].tolist(), key="funnel_country")

        if dashboard_page == "Operations":
            delivery_df = query_df("""SELECT DISTINCT delivery_status FROM orders WHERE delivery_status IS NOT NULL ORDER BY delivery_status""")
            seller_df = query_df("""SELECT DISTINCT seller_state FROM sellers WHERE seller_state IS NOT NULL ORDER BY seller_state""")
            selected_delivery_status = multi_select_filter("Delivery Status", delivery_df["delivery_status"].tolist(), key="delivery_status_filter")
            selected_seller_state = multi_select_filter("Seller State", seller_df["seller_state"].tolist(), key="seller_state_filter")

    # Default date boundaries for existing SQL helper functions
    date_bounds = query_df("""SELECT MIN(order_purchase_timestamp)::date AS min_date, MAX(order_purchase_timestamp)::date AS max_date FROM orders""")
    data_min = pd.to_datetime(date_bounds.loc[0, "min_date"]).date()
    data_max = pd.to_datetime(date_bounds.loc[0, "max_date"]).date()

    start_date = data_min
    end_date = data_max
        
# -------------------------------------------------------------------
# Database health indicator
# -------------------------------------------------------------------
try:
    health = scalar("SELECT 1", default=None)
    st.sidebar.success("PostgreSQL connected" if health == 1 else "PostgreSQL check failed")
except Exception as exc:
    st.sidebar.error("PostgreSQL unavailable")
    st.error(f"Could not connect to PostgreSQL: {exc}")
    st.info("Check DATABASE_URL in your .env file and confirm that PostgreSQL is running.")
    st.stop()

# -------------------------------------------------------------------
# PAGE 1: OVERVIEW
# -------------------------------------------------------------------
if main_section == "Business Dashboard" and dashboard_page == "Overview":
    st.header("Executive Overview")

    base_where, params = build_order_conditions(start_date, end_date, selected_state, selected_category, years=selected_year)
    revenue = scalar(f"""SELECT COALESCE(SUM(op.payment_value), 0) FROM orders o JOIN order_payments op ON op.order_id = o.order_id WHERE {base_where}""", params)
    orders = scalar(f"SELECT COUNT(DISTINCT o.order_id) FROM orders o WHERE {base_where}", params)
    customers = scalar(f"""SELECT COUNT(DISTINCT c.customer_unique_id) FROM orders o JOIN customers c ON c.customer_id = o.customer_id WHERE {base_where}""", params)  
    aov = float(revenue) / int(orders) if orders else 0
    review = scalar(f"""SELECT AVG(r.review_score) FROM order_reviews r JOIN orders o ON o.order_id = r.order_id WHERE {base_where}""", params, default=0)

    k1, k2, k3, k4, k5 = st.columns(5)

    revenue_value = float(revenue or 0)

    if revenue_value >= 1_000_000:
        revenue_display = f"₹{revenue_value / 1_000_000:.2f}M"
    elif revenue_value >= 1_000:
        revenue_display = f"₹{revenue_value / 1_000:.2f}K"
    else:
        revenue_display = f"₹{revenue_value:,.0f}"

    k1.metric("Total Revenue", revenue_display)
    k2.metric("Total Orders", f"{int(orders):,}")
    k3.metric("Average Order Value", money(aov))
    k4.metric("Total Customers", f"{int(customers):,}")
    k5.metric("Average Review Score", f"{float(review or 0):.2f} / 5")

    st.divider()
    left, right = st.columns(2)

    monthly = filtered_query("""SELECT DATE_TRUNC('month', o.order_purchase_timestamp)::date AS month, SUM(op.payment_value) AS revenue FROM orders o JOIN order_payments op 
        ON op.order_id = o.order_id WHERE {where_clause} GROUP BY 1 ORDER BY 1""", start_date, end_date, selected_state, selected_category, selected_year)
    
    with left:
        st.subheader("Monthly Revenue Trend")
        if not show_empty(monthly):
            fig = px.line(monthly, x="month", y="revenue", markers=True, title="Payment revenue by month")
            fig.update_layout(yaxis_title="", xaxis_title="")
            st.plotly_chart(fig, width="stretch")

    # Revenue by Customer State
    with right:
        title_col, order_col, n_col = st.columns([3, 1.2, 0.7])

        with title_col:
            st.subheader("Revenue by State")
        with order_col:
            state_order = st.selectbox("Order", ["Top N", "Bottom N"], key="state_revenue_order", label_visibility="collapsed")
        with n_col:
            state_n = st.number_input("N", min_value=1, max_value=27, value=10, key="state_revenue_n", label_visibility="collapsed")

        direction = "DESC" if state_order == "Top N" else "ASC"

        state_revenue = filtered_query(f"""SELECT c.customer_state, SUM(op.payment_value) AS revenue FROM orders o JOIN customers c ON c.customer_id = o.customer_id
            JOIN order_payments op ON op.order_id = o.order_id WHERE {{where_clause}} GROUP BY c.customer_state ORDER BY revenue {direction}
            LIMIT {int(state_n)}""", start_date, end_date, selected_state, selected_category, selected_year)

        if not show_empty(state_revenue):
            fig = px.bar(state_revenue, x="customer_state", y="revenue", title=f"{state_order.replace(' N', '')} {int(state_n)} states by payment revenue")
            fig.update_layout(xaxis_title="", yaxis_title="")
            st.plotly_chart(fig, width="stretch")

    # Revenue by Payment Method
    left, right = st.columns(2)

    payment = filtered_query(""" SELECT op.payment_type, SUM(op.payment_value) AS revenue FROM orders o JOIN order_payments op ON op.order_id = o.order_id
        WHERE {where_clause} GROUP BY op.payment_type ORDER BY revenue DESC""", start_date, end_date, selected_state, selected_category, selected_year)

    with left:
        st.subheader("Revenue by Payment Method")
        if not show_empty(payment):
            fig = px.pie(payment, names="payment_type", values="revenue", hole=0.45)
            st.plotly_chart(fig, width="stretch")

    # Top Categories by Product Revenue
    with right:
        title_col, order_col, n_col = st.columns([3, 1.2, 0.7])

        with title_col:
            st.subheader("Categories by Revenue")
        with order_col:
            category_order = st.selectbox("Order", ["Top N", "Bottom N"], key="category_revenue_order", label_visibility="collapsed")
        with n_col:
            category_n = st.number_input("N", min_value=1, max_value=71, value=10, key="category_revenue_n", label_visibility="collapsed")

        direction = "DESC" if category_order == "Top N" else "ASC"
        category_where, category_params = build_order_conditions(start_date, end_date, selected_state, selected_category, years=selected_year)

        category_params["category_n"] = int(category_n)

        category_revenue = query_df(f"""SELECT pct.product_category_name_english AS category, SUM(oi.total_value) AS product_revenue
            FROM orders o JOIN order_items oi ON oi.order_id = o.order_id JOIN products p ON p.product_id = oi.product_id 
            JOIN product_category_name_translation pct ON pct.product_category_name = p.product_category_name WHERE {category_where} GROUP BY 1 
            ORDER BY product_revenue {direction} LIMIT :category_n""", category_params)

        if not show_empty(category_revenue):
            fig = px.bar(category_revenue.sort_values("product_revenue"), x="product_revenue", y="category", orientation="h", 
                         title=f"{category_order.replace(' N', '')} {int(category_n)} categories by product revenue")
            fig.update_layout(xaxis_title="", yaxis_title="")
            st.plotly_chart(fig, width="stretch")

# -------------------------------------------------------------------
# PAGE 2: FUNNEL
# -------------------------------------------------------------------
elif main_section == "Business Dashboard" and dashboard_page == "Funnel":
    st.header("Funnel Analysis")

    cs_conditions = ["1=1"]
    cs_params = {}

    # Day of Week Filter
    if not selected_day:
        cs_conditions.append("1 = 0")
    else:
        cs_conditions.append("c.day_of_week = ANY(:days)")
        cs_params["days"] = selected_day

    # Main Category Filter
    if not selected_main_category:
        cs_conditions.append("1 = 0")
    else:
        cs_conditions.append("c.page_1_main_category = ANY(:main_categories)")
        cs_params["main_categories"] = selected_main_category

    # Country Filter
    if not selected_country:
        cs_conditions.append("1 = 0")
    else:
        cs_conditions.append("c.country = ANY(:countries)")
        cs_params["countries"] = selected_country

    cs_where = " AND ".join(cs_conditions)
    sessions = scalar(f"SELECT COUNT(DISTINCT c.session_id) FROM clickstream c WHERE {cs_where}", cs_params)
    clicks = scalar(f"SELECT COUNT(*) FROM clickstream c WHERE {cs_where}", cs_params)

    # Sequential Funnel Calculation
    page_df = query_df(f"""WITH filtered_sessions AS (SELECT DISTINCT c.session_id FROM clickstream c WHERE {cs_where}), 
                session_pages AS (SELECT c.session_id, BOOL_OR(c.page = 1) AS page1,
                BOOL_OR(c.page = 2) AS page2, BOOL_OR(c.page = 3) AS page3,
                BOOL_OR(c.page = 4) AS page4, BOOL_OR(c.page = 5) AS page5
                FROM clickstream c INNER JOIN filtered_sessions fs ON c.session_id = fs.session_id GROUP BY c.session_id)

        SELECT 1 AS page, COUNT(*) FILTER (WHERE page1) AS sessions FROM session_pages UNION ALL
        SELECT 2 AS page, COUNT(*) FILTER (WHERE page1 AND page2) FROM session_pages UNION ALL
        SELECT 3 AS page, COUNT(*) FILTER (WHERE page1 AND page2 AND page3) FROM session_pages UNION ALL
        SELECT 4 AS page, COUNT(*) FILTER (WHERE page1 AND page2 AND page3 AND page4) FROM session_pages UNION ALL
        SELECT 5 AS page, COUNT(*) FILTER (WHERE page1 AND page2 AND page3 AND page4 AND page5)
        FROM session_pages ORDER BY page""", cs_params)

    page1 = int(page_df.loc[page_df["page"] == 1, "sessions"].iloc[0])
    page5 = int(page_df.loc[page_df["page"] == 5, "sessions"].iloc[0])    
    avg_page = scalar(f"SELECT AVG(c.page) FROM clickstream c WHERE {cs_where}", cs_params, default=0)
    completion = (page5 / page1 * 100) if page1 else 0
    avg_clicks = (float(clicks) / float(sessions)) if sessions else 0

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Total Sessions", f"{int(sessions):,}")
    k2.metric("Total Clicks", f"{int(clicks):,}")
    k3.metric("Funnel Completion", f"{completion:.2f}%")
    k4.metric("Average Page Value", f"{float(avg_page or 0):.2f}")
    k5.metric("Clicks per Session", f"{round(avg_clicks):,}")

    # Additional Business KPIs - Connected through Product Mapping
    sales_kpis = query_df("""WITH mapped_categories AS (SELECT DISTINCT pm.product_category_name
            FROM product_mapping pm WHERE pm.page_1_main_category = ANY(:main_categories))

        SELECT COUNT(DISTINCT oi.order_id) AS total_orders, COUNT(DISTINCT p.product_id) AS products_sold, COALESCE(SUM(oi.total_value), 0) AS total_revenue,
            COUNT(DISTINCT p.product_category_name) AS mapped_categories FROM mapped_categories mc JOIN products p
            ON p.product_category_name = mc.product_category_name JOIN order_items oi ON oi.product_id = p.product_id""", {"main_categories": selected_main_category})

    mapped_revenue = float(sales_kpis.loc[0, "total_revenue"] or 0)
    total_orders = int(sales_kpis.loc[0, "total_orders"] or 0)
    products_sold = int(sales_kpis.loc[0, "products_sold"] or 0)
    mapped_categories_count = int(sales_kpis.loc[0, "mapped_categories"] or 0)
    avg_order_value = (mapped_revenue / total_orders if total_orders else 0)

    k6, k7, k8, k9, k10 = st.columns(5)

    k6.metric("Mapped Category Revenue", money(mapped_revenue))
    k7.metric("Total Category Orders", f"{total_orders:,}")
    k8.metric("Products Sold", f"{products_sold:,}")
    k9.metric("Average Order Value", money(avg_order_value))
    k10.metric("Mapped Categories", f"{mapped_categories_count:,}")

    st.caption("Note: Sales data for this Main Category is not mapped to the Olist dataset.")

    st.divider()
    left, right = st.columns(2)
    with left:
        st.subheader("Sessions Reaching Each Page")
        if not show_empty(page_df):
            fig = px.funnel(page_df, x="sessions", y=page_df["page"].astype(str), title="Funnel page reach")
            fig.update_layout(yaxis_title="Page", yaxis=dict(tickmode="linear", tick0=1, dtick=1))
            st.plotly_chart(fig, width="stretch")

    location_df = query_df(f"""SELECT c.location, COUNT(*) AS events FROM clickstream c WHERE {cs_where} GROUP BY c.location ORDER BY events DESC LIMIT 12""", cs_params)
    with right:
        st.subheader("Page Location Analysis")
        if not show_empty(location_df):
            fig = px.bar(location_df.sort_values("events"), x="events", y="location", orientation="h", title="Events by Page Location")
            fig.update_layout(xaxis_title="", yaxis_title="")
            st.plotly_chart(fig, width="stretch")

    col1, col2 = st.columns(2)

    # Category Engagement
    engagement = query_df(f"""SELECT c.page_1_main_category AS category, COUNT(*) AS clicks, COUNT(DISTINCT c.session_id) AS sessions
        FROM clickstream c WHERE {cs_where} GROUP BY c.page_1_main_category ORDER BY clicks DESC LIMIT 12""", cs_params)

    with col1:
        st.subheader("Category Engagement")
        if not show_empty(engagement):
            fig = px.treemap(engagement, path=["category"], values="clicks", color="sessions", hover_data=["sessions"], title="Category Engagement")
            fig.update_layout(height=350, margin=dict(l=5, r=5, t=35, b=5))
            st.plotly_chart(fig, width="stretch")

    # Model Photography Preference
    photo = query_df(f"""SELECT c.model_photography, COUNT(*) AS events FROM clickstream c WHERE {cs_where} GROUP BY c.model_photography ORDER BY events DESC""", cs_params)

    with col2:
        st.subheader("Model Photography Preference")
        if not show_empty(photo):
            fig = px.pie(photo, names="model_photography", values="events", hole=0.5)
            fig.update_layout(height=350, margin=dict(l=5, r=5, t=35, b=5), legend=dict(font=dict(size=10)))
            st.plotly_chart(fig, width="stretch")

# -------------------------------------------------------------------
# PAGE 3: CUSTOMERS
# -------------------------------------------------------------------
elif main_section == "Business Dashboard" and dashboard_page == "Customers":
    st.header("Customer Analytics")
    where, params = build_order_conditions(start_date, end_date, selected_state, None, years=selected_year)
    
    if not selected_review_score:
        where += " AND 1 = 0"
    else:
        where += """ AND EXISTS (
            SELECT 1 FROM order_reviews rf
            WHERE rf.order_id = o.order_id
              AND rf.review_score = ANY(:review_scores)
        )"""
        params["review_scores"] = [int(score) for score in selected_review_score]

    customer_base = f"""SELECT c.customer_unique_id, COUNT(DISTINCT o.order_id) AS order_count, SUM(op.payment_value) AS payment_revenue FROM orders o 
        JOIN customers c ON c.customer_id = o.customer_id LEFT JOIN order_payments op ON op.order_id = o.order_id WHERE {where} GROUP BY c.customer_unique_id"""
    
    customer_df = query_df(customer_base, params)
    total_customers = len(customer_df)
    repeat_customers = int((customer_df["order_count"] > 1).sum()) if not customer_df.empty else 0
    repeat_rate = repeat_customers / total_customers * 100 if total_customers else 0
    total_payment = customer_df["payment_revenue"].fillna(0).sum() if not customer_df.empty else 0
    clv = total_payment / total_customers if total_customers else 0
    review = scalar(f"""SELECT AVG(r.review_score) FROM order_reviews r JOIN orders o ON o.order_id = r.order_id WHERE {where}""", params, default=0)

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Total Customers", f"{total_customers:,}")
    k2.metric("Repeat Customers", f"{repeat_customers:,}")
    k3.metric("Repeat Customer Rate", f"{float(repeat_rate or 0):.2f}%")
    k4.metric("Average Review Score", f"{float(review or 0):.2f} / 5")
    k5.metric("Average Historical Revenue / Customer", money(clv))

    st.divider()
    left, right = st.columns(2)

    with left:
        title_col, order_col, n_col = st.columns([3, 1.2, 0.7])

        with title_col:
            st.subheader("Customer Distribution by State")
        with order_col:
            state_order = st.selectbox("Order", ["Top N", "Bottom N"], key="customer_state_order", label_visibility="collapsed")
        with n_col:
            state_n = st.number_input("N", min_value=1, max_value=27, value=10, key="customer_state_n", label_visibility="collapsed")

        direction = "DESC" if state_order == "Top N" else "ASC"

        state_customers = query_df(f"""SELECT c.customer_state, COUNT(DISTINCT c.customer_unique_id) AS customers FROM orders o JOIN customers c 
            ON c.customer_id = o.customer_id WHERE {where} GROUP BY c.customer_state ORDER BY customers {direction} LIMIT {int(state_n)}""", params)

        if not show_empty(state_customers):
            fig = px.bar(state_customers, x="customer_state", y="customers", title=f"{state_order.replace(' N', '')} {int(state_n)} States by Customers")
            fig.update_layout(xaxis_title="",yaxis_title="")
            st.plotly_chart(fig, width="stretch")

    payment = query_df(f"""SELECT op.payment_type, SUM(op.payment_value) AS revenue FROM orders o JOIN order_payments op ON op.order_id = o.order_id
        WHERE {where} GROUP BY op.payment_type ORDER BY revenue DESC""", params)
    
    with right:
        st.subheader("Revenue Contribution by Payment Method")
        if not show_empty(payment):
            fig = px.pie(payment, names="payment_type", values="revenue", hole=0.4)
            st.plotly_chart(fig, width="stretch")

    left, right = st.columns(2)

    segment = pd.DataFrame({"Customer Type": ["New / One-order", "Repeat"], "Customers": [max(total_customers - repeat_customers, 0), repeat_customers],})
    with left:
        st.subheader("New vs Repeat Customers")
        if total_customers:
            fig = px.pie(segment, names="Customer Type", values="Customers", hole=0.4)
            st.plotly_chart(fig, width="stretch")
        else:
            st.info("No customer data for the selected filters.")

    with right:
        title_col, order_col, n_col = st.columns([3, 1.2, 0.7])
        with title_col:
            st.subheader("Cities by Customers")

        with order_col:
            city_order = st.selectbox("Order", ["Top N", "Bottom N"], key="customer_city_order", label_visibility="collapsed")

        with n_col:
            city_n = st.number_input("N", min_value=1, max_value=41100, value=5, key="customer_city_n", label_visibility="collapsed")

        direction = "DESC" if city_order == "Top N" else "ASC"

        cities = query_df(f"""SELECT c.customer_city, COUNT(DISTINCT c.customer_unique_id) AS customers FROM orders o JOIN customers c ON c.customer_id = o.customer_id
            WHERE {where} GROUP BY c.customer_city ORDER BY customers {direction} LIMIT {int(city_n)}""", params)

        if not show_empty(cities):
            fig = px.bar(cities, x="customer_city", y="customers", title=f"{city_order.replace(' N', '')} {int(city_n)} Cities by Customers")
            fig.update_layout(xaxis_title="",yaxis_title="")
            st.plotly_chart(fig, width="stretch")

# -------------------------------------------------------------------
# PAGE 4: PRODUCTS
# -------------------------------------------------------------------
elif main_section == "Business Dashboard" and dashboard_page == "Products":
    st.header("Product Analytics")
    where, params = build_order_conditions(start_date, end_date, selected_state, None, years=selected_year)

    products = scalar("SELECT COUNT(DISTINCT product_id) FROM products")
    items = scalar(f"""SELECT COUNT(*) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id WHERE {where}""", params)
    avg_price = scalar(f"""SELECT AVG(oi.price) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id WHERE {where}""", params, default=0)
    avg_freight = scalar(f"""SELECT AVG(oi.freight_value) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id WHERE {where}""", params, default=0)
    distinct_item_orders = scalar(f"""SELECT COUNT(DISTINCT oi.order_id) FROM order_items oi JOIN orders o ON o.order_id = oi.order_id WHERE {where}""", params)
    avg_items = float(items) / int(distinct_item_orders) if distinct_item_orders else 0

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Total Products in Catalog", f"{int(products):,}")
    k2.metric("Purchased Order Items", f"{int(items):,}")
    k3.metric("Average Product Price", money(avg_price))
    k4.metric("Average Freight Cost", money(avg_freight))
    k5.metric("Average Items per Order", f"{avg_items:.2f}")

    st.divider()
    left, right = st.columns(2)

    # ------------------------------------------------
    # Categories by Items Sold
    # ------------------------------------------------
    with left:
        title_col, order_col, n_col = st.columns([3.5, 1.3, 0.8])

        with title_col:
            st.subheader("Categories by Items Sold")
        with order_col:
            sold_order = st.selectbox("Display", ["Top N", "Bottom N"], key="sold_order", label_visibility="collapsed")
        with n_col:
            sold_n = st.number_input("N", min_value=1, max_value=100, value=10, key="sold_n", label_visibility="collapsed")

        direction = "DESC" if sold_order == "Top N" else "ASC"

        category_sold = filtered_query(f"""SELECT pct.product_category_name_english AS category, COUNT(*) AS items_sold FROM orders o JOIN order_items oi 
            ON oi.order_id = o.order_id JOIN products p ON p.product_id = oi.product_id JOIN product_category_name_translation pct 
            ON pct.product_category_name = p.product_category_name WHERE {{where_clause}} GROUP BY 1 ORDER BY items_sold {direction} LIMIT {int(sold_n)}
        """, start_date, end_date, selected_state, selected_category, selected_year)

        if not show_empty(category_sold):
            fig = px.bar(category_sold.sort_values("items_sold"), x="items_sold", y="category", orientation="h", 
                         title=f"{sold_order.split()[0]} {int(sold_n)} Categories by Items Sold")
            fig.update_layout(xaxis_title="",yaxis_title="")
            st.plotly_chart(fig, width="stretch")

    # ------------------------------------------------
    # Categories by Average Price
    # ------------------------------------------------
    with right:
        title_col, order_col, n_col = st.columns([3.5, 1.3, 0.8])

        with title_col:
            st.subheader("Categories by Average Price")

        with order_col:
            price_order = st.selectbox("Display", ["Top N", "Bottom N"], key="price_order", label_visibility="collapsed")

        with n_col:
            price_n = st.number_input("N", min_value=1, max_value=100, value=10, key="price_n", label_visibility="collapsed")

        direction = "DESC" if price_order == "Top N" else "ASC"

        category_price = filtered_query(f"""SELECT pct.product_category_name_english AS category, AVG(oi.price) AS avg_price FROM orders o
            JOIN order_items oi ON oi.order_id = o.order_id JOIN products p ON p.product_id = oi.product_id JOIN product_category_name_translation pct
            ON pct.product_category_name = p.product_category_name WHERE {{where_clause}} GROUP BY 1 ORDER BY avg_price {direction} LIMIT {int(price_n)}
        """, start_date, end_date, selected_state, selected_category, selected_year)

        if not show_empty(category_price):
            fig = px.bar(category_price.sort_values("avg_price"), x="avg_price", y="category", orientation="h",
                title=f"{price_order.split()[0]} {int(price_n)} Categories by Average Price")
            fig.update_layout(xaxis_title="",yaxis_title="")
            st.plotly_chart(fig, width="stretch")

    # ------------------------------------------------
    # Categories by Average Freight Cost
    # ------------------------------------------------
    title_col, order_col, n_col = st.columns([3.5, 1.3, 0.8])

    with title_col:
        st.subheader("Categories by Average Freight Cost")
    with order_col:
        freight_order = st.selectbox("Display", ["Top N", "Bottom N"], key="freight_order", label_visibility="collapsed")
    with n_col:
        freight_n = st.number_input("N", min_value=1, max_value=100, value=10, key="freight_n", label_visibility="collapsed")

    direction = "DESC" if freight_order == "Top N" else "ASC"

    freight = filtered_query(f"""SELECT pct.product_category_name_english AS category, AVG(oi.freight_value) AS avg_freight FROM orders o
        JOIN order_items oi ON oi.order_id = o.order_id JOIN products p ON p.product_id = oi.product_id JOIN product_category_name_translation pct
        ON pct.product_category_name = p.product_category_name WHERE {{where_clause}} GROUP BY 1 ORDER BY avg_freight {direction}
        LIMIT {int(freight_n)}""", start_date, end_date, selected_state, selected_category, selected_year)

    if not show_empty(freight):
        fig = px.bar(freight.sort_values("avg_freight"), x="avg_freight", y="category", orientation="h",
            title=f"{freight_order.split()[0]} {int(freight_n)} Categories by Average Freight Cost")
        fig.update_layout(xaxis_title="",yaxis_title="")
        st.plotly_chart(fig, width="stretch")

# -------------------------------------------------------------------
# PAGE 5: OPERATIONS
# -------------------------------------------------------------------
elif main_section == "Business Dashboard" and dashboard_page == "Operations":
    st.header("Delivery & Operations Analytics")
    where, params = build_order_conditions(start_date, end_date, selected_state, selected_category, years=selected_year)

    # Apply Delivery Status and Seller State Filters
    ops_where = where
    ops_params = params.copy()

    if not selected_delivery_status:
        ops_where += " AND 1 = 0"
    else:
        ops_where += " AND o.delivery_status = ANY(:delivery_statuses)"
        ops_params["delivery_statuses"] = selected_delivery_status

    if not selected_seller_state:
        ops_where += " AND 1 = 0"
    else:
        ops_where += """ AND EXISTS (
            SELECT 1 FROM order_items oi_filter
            JOIN sellers s_filter ON s_filter.seller_id = oi_filter.seller_id
            WHERE oi_filter.order_id = o.order_id
              AND s_filter.seller_state = ANY(:seller_states)
        )"""
        ops_params["seller_states"] = selected_seller_state

    # KPI Calculations
    avg_delivery = scalar(f"SELECT AVG(o.delivery_days) FROM orders o WHERE {ops_where}", ops_params, default=0)
    total_orders = scalar(f"SELECT COUNT(DISTINCT o.order_id) FROM orders o WHERE {ops_where}",ops_params)
    on_time = scalar(f"""SELECT COUNT(DISTINCT o.order_id) FROM orders o WHERE {ops_where} AND o.late_days <= 0""", ops_params)
    late = scalar(f"""SELECT COUNT(DISTINCT o.order_id) FROM orders o WHERE {ops_where} AND o.late_days > 0""", ops_params)
    early_avg = scalar(f"SELECT AVG(o.early_days) FROM orders o WHERE {ops_where}", ops_params, default=0)
    late_avg = scalar(f"SELECT AVG(o.late_days) FROM orders o WHERE {ops_where}", ops_params, default=0)
    on_time_rate = float(on_time) / int(total_orders) * 100 if total_orders else 0
    late_rate = float(late) / int(total_orders) * 100 if total_orders else 0

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Average Delivery Days", f"{float(avg_delivery or 0):.0f}")
    k2.metric("On-Time Delivery Rate", pct(on_time_rate))
    k3.metric("Late Delivery Rate", pct(late_rate))
    k4.metric("Average Early Days", f"{float(early_avg or 0):.0f}")
    k5.metric("Average Late Days", f"{float(late_avg or 0):.0f}")

    st.divider()
    left, right = st.columns(2)

    # Delivery Status Distribution
    status = query_df(f"""SELECT o.delivery_status, COUNT(DISTINCT o.order_id) AS orders FROM orders o
        WHERE {ops_where} GROUP BY o.delivery_status ORDER BY orders DESC""", ops_params)

    with left:
        st.subheader("Delivery Status Distribution")
        if not show_empty(status):
            fig = px.pie(status, names="delivery_status", values="orders", hole=0.4)
            st.plotly_chart(fig, width="stretch")

    # Average Delivery Days by Seller State
    with right:
        title_col, order_col, n_col = st.columns([3.5, 1.3, 0.8])

        with title_col:
            st.subheader("Average Delivery Days by Seller State")
        with order_col:
            seller_order = st.selectbox("Display", ["Top N", "Bottom N"], key="seller_state_order", label_visibility="collapsed")
        with n_col:
            seller_n = st.number_input("N", min_value=1, max_value=27, value=10, key="seller_state_n", label_visibility="collapsed")

        direction = "DESC" if seller_order == "Top N" else "ASC"

        seller_state = query_df(f"""SELECT s.seller_state, AVG(o.delivery_days) AS avg_delivery_days FROM orders o JOIN order_items oi ON oi.order_id = o.order_id
            JOIN sellers s ON s.seller_id = oi.seller_id WHERE {ops_where} AND o.delivery_days IS NOT NULL AND s.seller_state = ANY(:seller_states)
            GROUP BY s.seller_state ORDER BY avg_delivery_days {direction} LIMIT {int(seller_n)}""", ops_params)

        if not show_empty(seller_state):
            fig = px.bar(seller_state, x="seller_state", y="avg_delivery_days")
            fig.update_layout(xaxis_title="",yaxis_title="")
            st.plotly_chart(fig, width="stretch")

    # Average Delivery Days by Month
    monthly_delivery = query_df(f"""SELECT DATE_TRUNC('month', o.order_purchase_timestamp)::date AS month, AVG(o.delivery_days) AS avg_delivery_days
        FROM orders o WHERE {ops_where} AND o.delivery_days IS NOT NULL GROUP BY 1 ORDER BY 1""", ops_params)

    st.subheader("Average Delivery Days by Month")

    if not show_empty(monthly_delivery):
        fig = px.line(monthly_delivery, x="month", y="avg_delivery_days", markers=True)
        fig.update_layout(xaxis_title="",yaxis_title="")
        st.plotly_chart(fig, width="stretch")

# -------------------------------------------------------------------
# AI BUSINESS ASSISTANT: Gemini Text-to-SQL 
# -------------------------------------------------------------------
elif main_section == "AI Business Assistant":
    st.header("🤖 AI Business Assistant")
    st.markdown("Ask questions about revenue, customers, products, payments, delivery, and funnel performance. "
        "The assistant works in natural language; SQL stays hidden unless you choose to view it.")

    gemini_ok, gemini_message = check_gemini()
    status_col1, status_col2 = st.columns(2)

    with status_col1:
        st.success("PostgreSQL connected")
    with status_col2:
        if gemini_ok:
            st.success(gemini_message)
        else:
            st.warning(gemini_message)

    top_left, top_right = st.columns([5, 1])
    with top_left:
        st.caption("Business-friendly answers by default · Technical details available on demand")
    with top_right:
        if st.button("＋ New chat", width="stretch"):
            st.session_state["assistant_messages"] = []
            for state_key in list(st.session_state.keys()):
                if state_key.startswith("show_sql_"):
                    del st.session_state[state_key]
            st.rerun()

    with st.expander("Suggested questions", expanded=not st.session_state.get("assistant_messages")):
        suggestions = ["What is the total revenue?", "Which product category generates the highest revenue?",
            "What is the average order value?", "Which state generates the highest revenue?",
            "What is the repeat customer rate?", "Which payment method is most popular?",
            "Show the monthly revenue trend.", "What is the funnel completion rate?", "Which sellers have the longest average delivery time?",]
        
        suggestion_cols = st.columns(3)
        for index, suggestion in enumerate(suggestions):
            with suggestion_cols[index % 3]:
                if st.button(suggestion, key=f"gemini_suggestion_{index}", width="stretch"):
                    st.session_state["assistant_question_input"] = suggestion
                    st.rerun()

    if "assistant_messages" not in st.session_state:
        st.session_state["assistant_messages"] = []

    def render_assistant_chart(data: pd.DataFrame, key: str):
        if data is None or data.empty:
            return
        numeric_cols = data.select_dtypes(include="number").columns.tolist()
        dimension_cols = [col for col in data.columns if col not in numeric_cols]

        if not numeric_cols or not dimension_cols or len(data) > 100:
            return
        x_col, y_col = dimension_cols[0], numeric_cols[0]
        
        if pd.api.types.is_datetime64_any_dtype(data[x_col]) or "month" in x_col.lower() or "date" in x_col.lower():
            chart = px.line(data, x=x_col, y=y_col, markers=True, title=f"{y_col.replace('_', ' ').title()} over time")
        elif len(data) <= 8:
            chart = px.bar(data, x=x_col, y=y_col, title=f"{y_col.replace('_', ' ').title()} by {x_col.replace('_', ' ').title()}")
        else:
            chart = px.bar(data.sort_values(y_col, ascending=True), x=y_col, y=x_col, orientation="h", 
                           title=f"{y_col.replace('_', ' ').title()} by {x_col.replace('_', ' ').title()}")
        st.plotly_chart(chart, width="stretch", key=f"assistant_chart_{key}")

    for index, message in enumerate(st.session_state.assistant_messages):
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message["role"] == "assistant" and message.get("sql"):
                button_key = f"show_sql_{index}"
                if button_key not in st.session_state:
                    st.session_state[button_key] = False
                label = "Hide SQL Query" if st.session_state[button_key] else "View SQL Query"
                if st.button(label, key=f"toggle_sql_button_{index}"):
                    st.session_state[button_key] = not st.session_state[button_key]
                if st.session_state[button_key]:
                    st.code(message["sql"], language="sql")
            if message["role"] == "assistant" and message.get("data") is not None:
                data = message["data"]
                if not data.empty:
                    render_assistant_chart(data, str(index))
                    with st.expander("View supporting data"):
                        st.dataframe(data, width="stretch", hide_index=True)
                        csv_data = data.to_csv(index=False).encode("utf-8")
                        st.download_button("Download results as CSV", data=csv_data, file_name="analytics_query_results.csv",
                            mime="text/csv", key=f"download_results_{index}",)
                else:
                    st.info("The query returned no matching rows.")

    question = st.chat_input("Ask a question about your e-commerce business...")
    suggested_question = st.session_state.pop("assistant_question_input", None)
    if suggested_question:
        question = suggested_question

    if question:
        st.session_state.assistant_messages.append({"role": "user", "content": question})
        if not gemini_ok:
            st.session_state.assistant_messages.append({"role": "assistant",
                "content": "Gemini is not configured yet. Add GEMINI_API_KEY in Streamlit Cloud → App settings → Secrets, or in your local .env file, then restart the app.",})
        else:
            history = st.session_state.assistant_messages[:-1]
            with st.spinner("Understanding your question and analysing your business data..."):
                try:
                    result = answer_business_question(question=question, engine=get_engine(DATABASE_URL), conversation_history=history,)
                    st.session_state.assistant_messages.append({"role": "assistant", "content": result["answer"],
                        "sql": result["sql"], "data": result["data"], "resolved_question": result.get("resolved_question"),})
                except Exception as exc:
                    error_message = str(exc)

                    if "503" in error_message or "UNAVAILABLE" in error_message:
                        user_message = ("Gemini is temporarily experiencing high demand. "
                            "Your question could not be processed right now. "
                            "Please try again in a minute.")
                    elif "429" in error_message or "RESOURCE_EXHAUSTED" in error_message:
                        user_message = ("Gemini API quota or rate limit reached. "
                            "Please wait before trying again.")
                    else:
                        user_message = ("Something went wrong while analysing your question. "
                            "Please check the application logs.")

                    st.session_state.assistant_messages.append({"role": "assistant","content": user_message,})
        st.rerun()