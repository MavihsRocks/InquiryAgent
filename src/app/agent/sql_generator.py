import re

from langchain_ollama import ChatOllama

from src.app.rag.retriever import build_schema_context


MODEL_NAME = "deepseek-r1:latest"


llm = ChatOllama(
    model=MODEL_NAME,
    base_url="http://localhost:11434",
    temperature=0
)


SQL_GENERATION_PROMPT = """
You are an expert PostgreSQL SQL query generator for a banking database.

Your task is to convert the user's natural-language question into
a valid PostgreSQL SELECT query.

DATABASE SCHEMA CONTEXT:
{schema_context}

USER QUESTION:
{question}

STRICT RULES:

1. Generate only PostgreSQL SELECT queries.
2. Use only tables provided in the database schema context.
3. Use only columns provided in the database schema context.
4. Follow the provided JOIN conditions exactly.
5. Use intermediate tables when required to connect tables.
6. Never invent table names, column names, or relationships.
7. Do not generate INSERT, UPDATE, DELETE, DROP, ALTER,
   CREATE, TRUNCATE, or any other modification statements.
8. Do not assume relationships that are not provided.
9. Use table aliases when they improve readability.
10. Use appropriate WHERE, GROUP BY, HAVING, and ORDER BY
    clauses when required by the question.
11. If the question cannot be answered using the provided schema,
    return exactly: CANNOT_ANSWER
12. Do not include explanations, comments, or Markdown code fences.

Return only the SQL query or CANNOT_ANSWER.
"""


def clean_sql_response(response):

    sql = response.strip()

    # Remove DeepSeek-R1 thinking section.
    sql = re.sub(
        r"<think>.*?</think>",
        "",
        sql,
        flags=re.DOTALL
    ).strip()

    # Remove Markdown SQL code fences.
    sql = re.sub(
        r"^```(?:sql)?\s*",
        "",
        sql,
        flags=re.IGNORECASE
    )

    sql = re.sub(
        r"\s*```$",
        "",
        sql
    )

    sql = sql.strip()

    if sql == "CANNOT_ANSWER":
        return sql

    return sql


def generate_sql(question):

    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    # STEP 1: Retrieve relevant database schema.
    schema_context = build_schema_context(question)

    # STEP 2: Prepare the prompt.
    prompt = SQL_GENERATION_PROMPT.format(
        schema_context=schema_context,
        question=question
    )

    # STEP 3: Generate SQL using DeepSeek-R1.
    response = llm.invoke(prompt)

    # STEP 4: Extract generated SQL.
    generated_sql = clean_sql_response(
        response.content
    )

    return generated_sql


if __name__ == "__main__":

    question = "Find clients who have loans"

    print("\nUSER QUESTION:")
    print(question)

    sql = generate_sql(question)

    print("\nGENERATED SQL:")
    print(sql)
