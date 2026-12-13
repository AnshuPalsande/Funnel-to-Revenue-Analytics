# AI-Powered Funnel-to-Revenue Analytics Platform

An interactive e-commerce analytics platform combining Business Intelligence, PostgreSQL, and Generative AI to transform raw business data into actionable insights.

🚀 **Live Application:** https://funnel-to-revenue-analytics.streamlit.app/

---

## Project Overview

The AI-Powered Funnel-to-Revenue Analytics Platform is designed to analyse e-commerce business performance through interactive dashboards and an AI-powered Business Assistant.

The platform integrates data analytics, SQL-based querying, data visualization, and Google's Gemini AI to help users understand revenue trends, customer behaviour, product performance, conversion funnels, and operational efficiency.

It also features a natural-language Text-to-SQL assistant that allows users to ask business questions without manually writing SQL queries.

## Application Screenshots

### AI Business Assistant – Revenue Analysis

The AI assistant explains why São Paulo (SP) generates the highest revenue, using supporting order and customer metrics alongside a revenue-by-state chart.

![AI Business Assistant revenue analysis](Screenshots/ai-revenue-by-state.png)

### AI Business Assistant – Funnel Conversion Analysis

The assistant identifies the sale page as a potential conversion bottleneck and compares its sessions and orders with other product categories.

![AI Business Assistant funnel conversion analysis](Screenshots/ai-funnel-conversion-analysis.png)

### Supporting Data – Funnel Analysis

The supporting results table displays sessions, orders, and conversion ratios for each page category, making the AI-generated insight easier to verify.

![Funnel analysis supporting data](Screenshots/funnel-supporting-data.png)

---

## Key Features

### 1. Executive Overview
- Total revenue and order analysis.
- Average Order Value (AOV).
- Total customer analysis.
- Average customer review score.
- Monthly revenue trends.
- Revenue distribution by customer state.
- Revenue contribution by payment method.
- Top and bottom product categories.

### 2. Funnel Analytics
- Customer sessions and click analysis.
- Funnel completion rate.
- Page-wise customer journey analysis.
- Category engagement analysis.
- Geographic browsing behaviour.
- Page location and photography preference analysis.

### 3. Customer Analytics
- Customer distribution by state and city.
- New versus repeat customer analysis.
- Repeat customer rate.
- Customer revenue analysis.
- Review score-based filtering.
- Payment method contribution.

### 4. Product Analytics
- Total products in catalogue.
- Purchased order items.
- Average product price.
- Average freight cost.
- Category-wise product analysis.
- Top and bottom categories by items sold, price, and freight cost.

### 5. Operations Analytics
- Average delivery time.
- On-time and late delivery rates.
- Early and late delivery analysis.
- Delivery status distribution.
- Seller-state performance.
- Monthly delivery trends.

### 6. AI Business Assistant

Powered by **Google Gemini AI**, the assistant enables users to interact with business data using natural language.

Key capabilities:
- Natural-language business queries.
- Automatic SQL query generation.
- Read-only SQL validation.
- PostgreSQL query execution.
- Business-friendly AI-generated explanations.
- Generated SQL inspection.
- Supporting data visualization.
- CSV export of query results.

**Example questions:**
- What is the total revenue?
- Which product category generates the highest revenue?
- What is the average order value?
- Which state generates the highest revenue?
- What is the repeat customer rate?
- Which payment method is most popular?
- Show the monthly revenue trend.

---

## Datasets and Data Sources

This project uses two public datasets to analyse different parts of the e-commerce journey: transactional business performance and on-site customer browsing behaviour.

### 1. Brazilian E-Commerce Public Dataset by Olist

**Source:** [Kaggle – Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)

This dataset contains approximately 100,000 orders placed on the Olist Store across Brazilian marketplaces between 2016 and 2018. It provides transactional and operational information across multiple related CSV tables, including:

- Orders and order status.
- Customers and customer locations.
- Order items, products, and product categories.
- Payments and payment methods.
- Sellers and seller locations.
- Customer reviews and geolocation information.

**Used in this project for:** revenue and order analysis, customer behaviour, repeat-customer analysis, product performance, payment analysis, geographic revenue distribution, and delivery/operational analytics.

**Dataset licence:** CC BY-NC-SA 4.0. Refer to the original Kaggle dataset page for the licence terms and attribution requirements.

### 2. Clickstream Data for Online Shopping

**Source:** [UCI Machine Learning Repository – Clickstream Data for Online Shopping](https://archive.ics.uci.edu/dataset/553/clickstream%2Bdata%2Bfor%2Bonline%2Bshopping)  
**Kaggle mirror:** [Clickstream Data for Online Shopping](https://www.kaggle.com/datasets/tunguz/clickstream-data-for-online-shopping)

This dataset contains 165,474 records of browsing activity from an online clothing store, collected over five months in 2008. It captures sequential clickstream behaviour and includes information such as session identifiers, click sequence, product category, clothing model, country, product colour, product price, page number, and the position of product photography on the page.

**Used in this project for:** session and click analysis, page/category engagement, customer browsing journeys, funnel behaviour, geographic browsing patterns, and analysis of product photography placement.

**Dataset licence:** CC BY 4.0, as stated by the UCI Machine Learning Repository.

### How the Datasets Complement Each Other

The Olist dataset provides the transactional view of e-commerce, while the clickstream dataset provides the behavioural view of online shopping sessions. Together, they support analysis of both business outcomes and browsing behaviour.

The datasets originate from different sources, time periods, and store contexts. They are used as separate analytical sources in this project; their records should not be interpreted as belonging to the same customers or as a directly joined dataset.

---

## Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python |
| Frontend & Dashboard | Streamlit |
| Data Analysis | Pandas |
| Data Visualization | Plotly |
| Database | PostgreSQL |
| Database Hosting | Neon |
| Database Connectivity | SQLAlchemy |
| Generative AI | Google Gemini API |
| Text-to-SQL | Gemini-powered SQL generation |
| SQL Validation | SQLGlot |
| Version Control | Git and GitHub |
| Deployment | Streamlit Community Cloud |

---

## Project Structure

```text
AI-Powered Funnel and Product Analytics Platform for Revenue Intelligence/
│
├── Data/
├── Notebooks/
├── Power BI/
├── SQL/
│
├── Streamlit/
│   ├── app.py
│   ├── ai_assistant.py
│   ├── requirements.txt
│   └── .gitignore
│
├── Screenshots/
│   ├── ai-funnel-conversion-analysis.png
│   ├── ai-revenue-by-state.png
│   └── funnel-supporting-data.png
│
├── funnel_backup.dump
└── README.md
```

---

## Installation and Setup

### Prerequisites

- Python 3.10 or higher
- PostgreSQL database
- Google Gemini API key
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/AnshuPalsande/Funnel-to-Revenue-Analytics.git
```

```bash
cd Funnel-to-Revenue-Analytics
```

### 2. Install Dependencies

```bash
pip install -r Streamlit/requirements.txt
```

### 3. Configure Environment Variables

Create a `.env` file inside the `Streamlit` directory.

```env
DATABASE_URL=your_postgresql_connection_string
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=your_gemini_model
```

Replace the placeholder values with your actual credentials.

### 4. Run the Application

```bash
cd Streamlit
streamlit run app.py
```

The application will run locally at:

```text
http://localhost:8501
```

---

## AI Business Assistant – Workflow

The AI assistant uses a Text-to-SQL workflow to convert natural-language questions into database queries.

**Workflow:**

1. **User Input:** User asks a business question in natural language.
2. **Question Understanding:** Gemini interprets the question and identifies the required business metrics.
3. **SQL Generation:** Gemini generates a PostgreSQL query.
4. **SQL Validation:** SQLGlot-based validation checks the generated query and restricts execution to read-only analytical operations.
5. **Database Execution:** SQLAlchemy executes the validated query against PostgreSQL.
6. **Result Processing:** Query results are processed using Pandas.
7. **AI Explanation:** Gemini converts the results into understandable business insights.
8. **Visualization:** Results are presented through supporting tables and interactive charts.

---

## Deployment

The application is deployed using **Streamlit Community Cloud**, with Neon PostgreSQL providing cloud database hosting.

### Deployment Configuration

Configure the following secrets in Streamlit Community Cloud:

```toml
DATABASE_URL = "your_postgresql_connection_string"
GEMINI_API_KEY = "your_gemini_api_key"
GEMINI_MODEL = "your_gemini_model"
```

Never commit API keys, database credentials, or sensitive configuration files to GitHub.

---

## Business Value

The platform helps users:

- Monitor important business performance indicators.
- Understand revenue and sales trends.
- Identify high-performing product categories.
- Analyse customer purchasing and retention patterns.
- Evaluate delivery and operational efficiency.
- Explore business data through natural-language questions.
- Generate data-driven insights without manually writing SQL queries.

---

## Future Enhancements

- Predictive sales and revenue forecasting.
- Customer churn prediction.
- Advanced customer segmentation.
- Automated business intelligence reports.
- Product recommendation analytics.
- Advanced conversion and purchase attribution.

---
