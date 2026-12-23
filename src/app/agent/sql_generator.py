import logging
import re
import os
from dotenv import load_dotenv
from pathlib import Path
import sys

from langchain_ollama import ChatOllama

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from src.app.utils.ollama_utils import check_ollama_health, is_ollama_available

load_dotenv()

if not is_ollama_available():
    logger.warning("Ollama is not available. SQL generation will use fallback behavior.")

from src.app.rag.retriever import build_schema_context


MODEL_NAME = os.getenv("OLLAMA_SQL_MODEL", "deepseek-r1:latest")


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)


llm = ChatOllama(
    model=MODEL_NAME,
    base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
    temperature=float(os.getenv("TEMPERATURE", 0))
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
        logger.error("Question cannot be empty.")
        raise ValueError("Question cannot be empty.")

    logger.info(f"Generating SQL for question: {question}")

    # STEP 1: Retrieve relevant database schema.
    logger.info("Step 1: Retrieving database schema context...")
    schema_context = build_schema_context(question)

    # STEP 2: Prepare the prompt.
    logger.info("Step 2: Preparing prompt...")
    prompt = SQL_GENERATION_PROMPT.format(
        schema_context=schema_context,
        question=question
    )
    logger.info(f"Prompt prepared:\n{prompt}")

    # STEP 3: Generate SQL using DeepSeek-R1.
    logger.info("Step 3: Generating SQL with LLM...")
    try:
        response = llm.invoke(prompt)
    except Exception as e:
        logger.error(f"Ollama request failed: {e}")
        return "CANNOT_ANSWER: Unable to connect to Ollama service."

    # STEP 4: Extract generated SQL.
    logger.info("Step 4: Cleaning SQL response...")
    generated_sql = clean_sql_response(
        response.content
    )

    logger.info(f"Generated SQL: {generated_sql}")
    return generated_sql


if __name__ == "__main__":

    question = "Find clients who have loans"

    print("\nUSER QUESTION:")
    print(question)

    sql = generate_sql(question)

    print("\nGENERATED SQL:")
    print(sql)
