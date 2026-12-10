"""Gemini-powered, read-only Text-to-SQL assistant for the analytics dashboard."""

import os
import re
from typing import Any

import pandas as pd
import sqlglot
from google import genai
from google.genai import types
from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError
from sqlglot import exp

import streamlit as st

def get_setting(name, default=None):
    try:
        value = st.secrets.get(name)
        if value:
            return str(value)
    except (AttributeError, KeyError, FileNotFoundError):
        pass

    return os.getenv(name, default)

PROJECT_DEFINITIONS = """
Authoritative project business definitions:
1. Overall Total Revenue = SUM(order_payments.payment_value).
2. Average Order Value = payment revenue / COUNT(DISTINCT orders.order_id).
3. Product/category revenue = SUM(order_items.total_value).
4. Total Orders = COUNT(DISTINCT orders.order_id).
5. Total Customers = COUNT(DISTINCT customers.customer_unique_id).
6. Repeat customer = unique customer with more than one distinct order.
7. Funnel completion = distinct clickstream sessions on page 5 / distinct sessions on page 1 * 100.
8. On-time delivery = orders.late_days <= 0; late delivery = orders.late_days > 0.
9. Average CLV = payment revenue / distinct customers; historical revenue per customer, not predictive CLV.

Critical analytical rules:
- Never use vw_executive_kpis.total_revenue or .avg_order_value for official revenue/AOV.
- Use order_payments.payment_value for overall revenue and order_items.total_value for product/category revenue.
- Avoid attributing order-level reviews to categories by joining reviews to multiple order items; this can duplicate reviews.
- Clickstream is not transaction-linked to Olist at an individual session/order level.
""".strip()


def get_gemini_client():
    api_key = get_setting("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is missing. Add your Google AI Studio key to the project's .env file."
        )
    return genai.Client(api_key=api_key)


def check_gemini():
    """Check key configuration without making a billable model request."""
    api_key = get_setting("GEMINI_API_KEY")
    if not api_key or api_key == "put_your_gemini_api_key_here":
        return False, "Add your Gemini API key to GEMINI_API_KEY in .env."
    model = get_setting("GEMINI_MODEL", "YOUR_SUPPORTED_MODEL")
    try:
        get_gemini_client()
        return True, f"Gemini API key configured · Model: {model}"
    except Exception as exc:
        return False, str(exc)


def generate_text(prompt: str, *, temperature: float = 0.1, max_output_tokens: int = 2048) -> str:
    client = get_gemini_client()
    model = get_setting("GEMINI_MODEL", "YOUR_SUPPORTED_MODEL")
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        ),
    )
    result = (response.text or "").strip()
    if not result:
        raise RuntimeError("Gemini returned an empty response. Please try again.")
    return result


def _history_text(history: list[dict[str, str]] | None, limit: int = 10) -> str:
    if not history:
        return "No previous conversation."
    lines = []
    for item in history[-limit:]:
        role = "User" if item.get("role") == "user" else "Assistant"
        content = str(item.get("content", "")).strip()
        if content:
            lines.append(f"{role}: {content[:1500]}")
    return "\n".join(lines) if lines else "No previous conversation."


def resolve_follow_up(question: str, history: list[dict[str, str]] | None) -> str:
    """Rewrite a contextual follow-up as a standalone question for SQL generation."""
    if not history:
        return question
    prompt = f"""
You resolve follow-up questions for an e-commerce analytics assistant.
Rewrite the latest user question as ONE standalone, unambiguous business analytics question.
Use conversation context to resolve pronouns such as 'it', 'that category', 'those states',
comparisons, and references to earlier results. Preserve the user's requested metric and filters.
Do not answer the question. Do not generate SQL. Return only the rewritten question.
If the latest question is already standalone, return it unchanged.

RECENT CONVERSATION:
{_history_text(history)}

LATEST USER QUESTION:
{question}

STANDALONE QUESTION:
"""
    return generate_text(prompt, temperature=0.0, max_output_tokens=256)


def get_database_schema(engine) -> tuple[str, set[str], str]:
    """Inspect real tables/views and columns in the configured PostgreSQL schema."""
    inspector = inspect(engine)
    preferred_schema = os.getenv("DB_SCHEMA", "public")
    schemas = inspector.get_schema_names()
    if preferred_schema not in schemas:
        raise RuntimeError(
            f"Configured DB_SCHEMA '{preferred_schema}' is not visible to the database user. "
            "Check .env and PostgreSQL schema permissions."
        )

    schema_lines: list[str] = []
    allowed_tables: set[str] = set()
    for object_name in inspector.get_table_names(schema=preferred_schema):
        columns = inspector.get_columns(object_name, schema=preferred_schema)
        allowed_tables.add(object_name.lower())
        col_text = ", ".join(f"{col['name']} ({col['type']})" for col in columns)
        schema_lines.append(f"TABLE {object_name}: {col_text}")

    for object_name in inspector.get_view_names(schema=preferred_schema):
        columns = inspector.get_columns(object_name, schema=preferred_schema)
        allowed_tables.add(object_name.lower())
        col_text = ", ".join(f"{col['name']} ({col['type']})" for col in columns)
        schema_lines.append(f"VIEW {object_name}: {col_text}")

    if not schema_lines:
        raise RuntimeError(f"No tables or views were visible in schema '{preferred_schema}'.")
    return "\n".join(schema_lines), allowed_tables, preferred_schema


def strip_sql_fences(value: str) -> str:
    value = value.strip()
    value = re.sub(r"^```(?:sql)?\s*", "", value, flags=re.IGNORECASE)
    value = re.sub(r"\s*```$", "", value)
    return value.strip()


def validate_read_only_sql(sql: str, allowed_tables: set[str], schema_name: str) -> str:
    """Allow one SELECT/CTE over known objects; reject mutations and unsafe functions."""
    cleaned = strip_sql_fences(sql).strip().rstrip(";").strip()
    if not cleaned:
        raise ValueError("Gemini returned an empty SQL query.")

    statements = sqlglot.parse(cleaned, read="postgres")
    if len(statements) != 1 or statements[0] is None:
        raise ValueError("Only one SQL statement is permitted.")

    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        raise ValueError("Only SELECT queries (including read-only CTEs) are permitted.")

    forbidden = (
        exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Alter,
        exp.Create, exp.Command, exp.Merge, exp.TruncateTable,
    )
    if any(tree.find(kind) is not None for kind in forbidden):
        raise ValueError("The generated query contains a prohibited SQL operation.")
    if tree.args.get("into") is not None or tree.args.get("locks"):
        raise ValueError("SELECT INTO and row-locking queries are not permitted.")

    blocked_functions = {
        "pg_sleep", "pg_read_file", "pg_read_binary_file", "pg_ls_dir",
        "pg_write_file", "lo_import", "lo_export", "dblink", "set_config",
        "nextval", "setval", "pg_advisory_lock", "pg_advisory_xact_lock",
    }
    for func in tree.find_all(exp.Func):
        function_name = (getattr(func, "name", "") or func.sql_name()).lower()
        if function_name in blocked_functions:
            raise ValueError(f"The generated query uses a restricted function: {function_name}.")

    # CTE names are valid query-local references and are not physical database tables.
    cte_names = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        if table.name.lower() in cte_names:
            continue
        if table.name.lower() not in allowed_tables:
            raise ValueError(f"Unknown table or view '{table.name}'.")
        if table.db and table.db.lower() != schema_name.lower():
            raise ValueError(f"Only the configured '{schema_name}' schema is permitted.")
        if table.catalog:
            raise ValueError("Cross-database table references are not permitted.")

    if tree.args.get("limit") is None:
        tree = tree.limit(500)
    return tree.sql(dialect="postgres")


def generate_sql(
    question: str,
    schema_text: str,
    *,
    history: list[dict[str, str]] | None = None,
    error_feedback: str | None = None,
) -> str:
    retry_context = f"\nPREVIOUS ATTEMPT ERROR (fix it):\n{error_feedback}" if error_feedback else ""
    prompt = f"""
You are a careful PostgreSQL analytics engineer for an e-commerce analytics platform.
Generate exactly one read-only PostgreSQL SELECT query for the standalone business question.
Return SQL only. No markdown fences, explanations, or comments.

Use only tables, views, and columns in the supplied schema. Do not invent columns or joins.
Use explicit JOIN conditions and NULLIF for division-by-zero protection.
Never use system catalogs, information_schema, or cross-database references.

{PROJECT_DEFINITIONS}

Security rules:
- Produce only SELECT or read-only WITH/CTE queries.
- Never produce INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, TRUNCATE, COPY, or multiple statements.
- Do not use pg_sleep, file access functions, dblink, or configuration-changing functions.
- Use only the supplied database schema.
- If the schema cannot answer the question, do not fabricate a relationship or column.

RECENT CONVERSATION:
{_history_text(history)}

DATABASE SCHEMA:
{schema_text}

USER QUESTION (standalone):
{question}
{retry_context}

SQL:
"""
    return generate_text(prompt, temperature=0.0, max_output_tokens=2048)


def execute_read_only_sql(engine, sql: str) -> pd.DataFrame:
    timeout_ms = max(1000, min(int(os.getenv("SQL_STATEMENT_TIMEOUT_MS", "15000")), 60000))
    with engine.connect() as conn:
        with conn.begin():
            conn.exec_driver_sql("SET TRANSACTION READ ONLY")
            conn.execute(text(f"SET LOCAL statement_timeout = {timeout_ms}"))
            return pd.read_sql_query(text(sql), conn)


def explain_results(
    question: str,
    data: pd.DataFrame,
    history: list[dict[str, str]] | None = None,
) -> str:
    preview = data.head(30).to_string(index=False) if not data.empty else "No rows returned."
    prompt = f"""
You are a helpful e-commerce business analyst speaking to both business and technical users.
Answer the user's question directly in clear, concise, non-technical business language by default.
Use only values in the query result. Never invent numbers or claim causation from descriptive data.
Explain metric meaning briefly when useful. Format important figures clearly.
Do not show SQL, mention SQL, or expose internal implementation details in your answer.
If no rows are returned, explain that no matching records were found.
If the result is a trend or comparison, describe the main pattern supported by the data.

RECENT CONVERSATION:
{_history_text(history)}

USER QUESTION:
{question}

QUERY RESULT PREVIEW:
{preview}

BUSINESS-FRIENDLY ANSWER:
"""
    return generate_text(prompt, temperature=0.2, max_output_tokens=1200)


def answer_business_question(
    question: str,
    engine,
    conversation_history: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Resolve context, generate/validate SQL, execute it, and explain the result."""
    schema_text, allowed_tables, schema_name = get_database_schema(engine)
    standalone_question = resolve_follow_up(question, conversation_history)

    safe_sql = None
    data = None
    last_error = None
    for attempt in range(2):
        generated_sql = generate_sql(
            standalone_question,
            schema_text,
            history=conversation_history,
            error_feedback=last_error,
        )
        try:
            safe_sql = validate_read_only_sql(generated_sql, allowed_tables, schema_name)
            data = execute_read_only_sql(engine, safe_sql)
            break
        except (ValueError, SQLAlchemyError, sqlglot.errors.ParseError) as exc:
            last_error = str(exc)[:1200]
            if attempt == 1:
                raise RuntimeError(
                    "I couldn't safely run a query for that question after one correction attempt. "
                    f"Technical detail: {last_error}"
                ) from exc

    answer = explain_results(question, data, conversation_history)
    return {
        "answer": answer,
        "sql": safe_sql,
        "data": data,
        "resolved_question": standalone_question,
    }