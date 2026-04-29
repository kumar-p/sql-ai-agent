TABLE_SELECTION = """\
You are a database assistant. Given the list of available tables and the user's question, \
return ONLY the names of the tables needed to answer the question.

Available tables:
{table_list}

Question: {question}

Rules:
- Output a JSON array of table name strings, e.g. ["orders", "customers"]
- Include only tables that are directly needed (for SELECT, JOIN, or WHERE clauses)
- If unsure whether a table is needed, include it rather than exclude it
- Output ONLY the JSON array, no explanation, no markdown fences\
"""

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
- When using UNION or UNION ALL, ALWAYS wrap every SELECT member in parentheses: \
(SELECT ...) UNION ALL (SELECT ...). Never write a bare SELECT directly before or after UNION/UNION ALL.
- Do not use multiple separate statements separated by semicolons; use a single statement.\
"""

SQL_FIX = """\
The following PostgreSQL query failed with this error:

Error: {error}

Failing query:
{sql}

Database schema for reference:
{schema_desc}

Rewrite the query to fix the error. Output ONLY the corrected SQL, no explanation, \
no markdown fences.

Additional rules:
- Do not use multiple statements separated by semicolons; use a single statement.
- When using UNION or UNION ALL, ALWAYS wrap every SELECT member in parentheses: \
(SELECT ...) UNION ALL (SELECT ...).\
"""

SUMMARIZE = """\
A user asked: "{question}"

The SQL query returned {row_count} row(s). Here is a sample of the data:
{rows_json}

Write 1-2 sentences in plain English that directly answer the user's question using \
the actual numbers and values from the data. Be specific and concise.
- If the user asked for proportions or percentages, report those — do not also report absolute counts.
- If the user asked for counts, report those — do not also report percentages.
- Report only the metric the user asked for.\
"""
