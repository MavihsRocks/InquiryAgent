import os

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from src.app.db.connection import get_engine
from src.app.sql.sql_validator import SQLValidator


MAX_ROWS = int(os.getenv("MAX_RESULT_ROWS", "100"))


def execute_sql(sql: str) -> dict:

    validator = SQLValidator()

    validation = validator.validate(sql)

    if isinstance(validation, tuple):
        is_valid = validation[0]
        error = validation[1] if len(validation) > 1 else "Invalid SQL"
    elif isinstance(validation, dict):
        is_valid = validation.get("valid", validation.get("is_valid", False))
        error = validation.get("error", "Invalid SQL")
    elif isinstance(validation, bool):
        is_valid = validation
        error = "Invalid SQL"
    else:
        is_valid = True
        error = None

    if not is_valid:
        raise ValueError(str(error))

    engine = get_engine()

    try:
        with engine.connect() as connection:
            with connection.begin():

                connection.execute(
                    text("SET TRANSACTION READ ONLY")
                )

                result = connection.execute(text(sql))

                columns = list(result.keys())

                rows = [
                    dict(row._mapping)
                    for row in result.fetchmany(MAX_ROWS + 1)
                ]

                truncated = len(rows) > MAX_ROWS
                rows = rows[:MAX_ROWS]

                return {
                    "success": True,
                    "columns": columns,
                    "rows": rows,
                    "row_count": len(rows),
                    "truncated": truncated
                }

    except SQLAlchemyError as e:
        raise RuntimeError(f"Database execution failed: {str(e)}")