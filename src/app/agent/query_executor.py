
from src.app.sql.sql_validator import SQLValidator
from src.app.db.connection import execute_query


validator = SQLValidator()


def execute_validated_query(sql):

    # STEP 1: Validate SQL.
    is_valid, messages = validator.validate(sql)

    if not is_valid:
        return {
            "success": False,
            "stage": "validation",
            "messages": messages
        }

    # STEP 2: Execute validated SQL.
    result = execute_query(sql)

    if not result["success"]:
        return {
            "success": False,
            "stage": "execution",
            "error": result["error"]
        }

    # STEP 3: Return database results.
    return {
        "success": True,
        "stage": "completed",
        "columns": result["columns"],
        "rows": result["rows"],
        "row_count": result["row_count"]
    }


if __name__ == "__main__":

    test_sql = """
    SELECT DISTINCT c.client_id
    FROM client c
    JOIN disp d
        ON c.client_id = d.client_id
    JOIN account a
        ON d.account_id = a.account_id
    JOIN loan l
        ON a.account_id = l.account_id
    LIMIT 10;
    """

    result = execute_validated_query(test_sql)

    print("\nEXECUTION RESULT:")
    print(result)
