
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect


# --------------------------------------------------
# Configuration
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
load_dotenv(PROJECT_ROOT / ".env")

DATABASE_URL = os.getenv("DATABASE_URL")

OUTPUT_FILE = PROJECT_ROOT / "src" / "config" / "schema.json"
DB_SCHEMA = "public"


if not DATABASE_URL:
    raise ValueError("DATABASE_URL is missing from .env")


# --------------------------------------------------
# Database connection
# --------------------------------------------------

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
inspector = inspect(engine)


# --------------------------------------------------
# Schema extraction
# --------------------------------------------------

def extract_schema():

    schema_data = {
        "database": "banking_poc",
        "schema": DB_SCHEMA,
        "tables": {},
        "relationships": []
    }

    table_names = inspector.get_table_names(schema=DB_SCHEMA)

    print(f"Found {len(table_names)} tables")

    for table_name in table_names:

        print(f"Extracting: {table_name}")

        # Columns
        columns = inspector.get_columns(
            table_name,
            schema=DB_SCHEMA
        )

        column_data = {}

        for column in columns:

            column_data[column["name"]] = {
                "name": column["name"],
                "type": str(column["type"]),
                "nullable": column["nullable"],
                "default": str(column["default"])
                if column["default"] is not None else None,
                "description": column.get("comment") or ""
            }

        # Primary key (including composite keys)
        pk_constraint = inspector.get_pk_constraint(
            table_name,
            schema=DB_SCHEMA
        )

        primary_keys = pk_constraint.get(
            "constrained_columns", []
        ) or []

        # Foreign keys
        foreign_keys = inspector.get_foreign_keys(
            table_name,
            schema=DB_SCHEMA
        )

        fk_data = []

        for fk in foreign_keys:

            fk_info = {
                "name": fk.get("name"),
                "columns": fk.get("constrained_columns", []),
                "referenced_table": fk.get("referred_table"),
                "referenced_columns": fk.get("referred_columns", []),
                "referenced_schema": fk.get("referred_schema") or DB_SCHEMA
            }

            fk_data.append(fk_info)

            schema_data["relationships"].append({
                "source_table": table_name,
                "source_columns": fk_info["columns"],
                "target_table": fk_info["referenced_table"],
                "target_columns": fk_info["referenced_columns"],
                "constraint_name": fk_info["name"]
            })

        # Unique constraints
        unique_constraints = inspector.get_unique_constraints(
            table_name,
            schema=DB_SCHEMA
        )

        unique_data = [
            {
                "name": constraint.get("name"),
                "columns": constraint.get("column_names", [])
            }
            for constraint in unique_constraints
        ]

        # Indexes
        indexes = inspector.get_indexes(
            table_name,
            schema=DB_SCHEMA
        )

        index_data = [
            {
                "name": index.get("name"),
                "columns": index.get("column_names", []),
                "unique": index.get("unique", False)
            }
            for index in indexes
        ]

        # Table description, if available
        try:
            table_comment = inspector.get_table_comment(
                table_name,
                schema=DB_SCHEMA
            ).get("text") or ""
        except NotImplementedError:
            table_comment = ""

        schema_data["tables"][table_name] = {
            "description": table_comment,
            "columns": column_data,
            "primary_key": {
                "name": pk_constraint.get("name"),
                "columns": primary_keys
            },
            "foreign_keys": fk_data,
            "unique_constraints": unique_data,
            "indexes": index_data
        }

    return schema_data


# --------------------------------------------------
# Save JSON
# --------------------------------------------------

def main():

    try:
        schema_data = extract_schema()

        OUTPUT_FILE.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
            json.dump(
                schema_data,
                file,
                indent=4,
                ensure_ascii=False
            )

        print("\nSchema extraction successful!")
        print(f"Tables extracted: {len(schema_data['tables'])}")
        print(
            f"Relationships found: "
            f"{len(schema_data['relationships'])}"
        )
        print(f"Output: {OUTPUT_FILE}")

    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
