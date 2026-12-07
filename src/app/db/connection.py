
import os

from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
print(f"DATABASE_URL: {DATABASE_URL}")

if not DATABASE_URL:
    raise ValueError("DATABASE_URL is missing from .env")

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True
)


def execute_query(sql):

    try:
        with engine.connect() as connection:

            result = connection.execute(text(sql))

            columns = list(result.keys())

            rows = [
                dict(row._mapping)
                for row in result.fetchall()
            ]

            return {
                "success": True,
                "columns": columns,
                "rows": rows,
                "row_count": len(rows)
            }

    except SQLAlchemyError as e:

        return {
            "success": False,
            "error": str(e),
            "columns": [],
            "rows": [],
            "row_count": 0
        }


if __name__ == "__main__":

    test_sql = """
    SELECT DISTINCT client_id
    FROM client
    LIMIT 5;
    """

    result = execute_query(test_sql)

    print("\nQUERY RESULT:")
    print(result)
