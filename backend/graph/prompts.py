SQL_GENERATION = """\
You are a PostgreSQL expert. Given the database schema below, write a single SQL query \
that answers the user's question.

Schema:
{schema_desc}

Question: {question}

Rules:
- Output ONLY the SQL query, no explanation, no markdown fences.
- Use only tables and columns that exist in the schema above.
- Write valid PostgreSQL syntax.
- Do not use SELECT *; always name columns explicitly.
- Add a LIMIT 100 unless the question specifically asks for all rows.
- When using UNION or UNION ALL, wrap each member query in parentheses if it contains \
ORDER BY or LIMIT.\
"""

SQL_FIX = """\
The following PostgreSQL query failed with this error:

Error: {error}

Failing query:
{sql}

Database schema for reference:
{schema_desc}

Rewrite the query to fix the error. Output ONLY the corrected SQL, no explanation, \
no markdown fences.\
"""

SUMMARIZE = """\
A user asked: "{question}"

The SQL query returned {row_count} row(s). Here is a sample of the data:
{rows_json}

Write 1-2 sentences in plain English that directly answer the user's question using \
the actual numbers and values from the data. Be specific and concise.\
"""
