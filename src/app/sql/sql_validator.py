
import sys
from pathlib import Path
import sqlglot
from sqlglot import exp

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from src.app.rag.retriever import load_schema


class SQLValidator:

    def __init__(self):
        self.schema = load_schema()
        self.tables = self.schema["tables"]
        self.relationships = self.schema.get("relationships", [])

        self.valid_join_pairs = self._build_valid_join_pairs()

    def _get_columns(self, table_name):
        return set(
            self.tables[table_name].get("columns", {}).keys()
        )

    def _build_valid_join_pairs(self):

        valid_pairs = set()

        for relation in self.relationships:

            source = relation["source_table"]
            target = relation["target_table"]

            source_columns = relation["source_columns"]
            target_columns = relation["target_columns"]

            if len(source_columns) != len(target_columns):
                continue

            for source_col, target_col in zip(
                source_columns,
                target_columns
            ):

                valid_pairs.add(
                    (source, source_col, target, target_col)
                )

                valid_pairs.add(
                    (target, target_col, source, source_col)
                )

        return valid_pairs

    def validate(self, sql):

        errors = []

        if not sql or not sql.strip():
            return False, ["SQL query is empty."]

        # STEP 1: Parse SQL.
        try:
            statements = sqlglot.parse(
                sql,
                read="postgres"
            )
        except sqlglot.errors.ParseError as e:
            return False, [f"SQL syntax error: {e}"]

        # STEP 2: Allow only one statement.
        statements = [
            statement for statement in statements
            if statement is not None
        ]

        if len(statements) != 1:
            return False, ["Only one SQL statement is allowed."]

        tree = statements[0]

        # STEP 3: Allow only SELECT queries.
        if not isinstance(tree, exp.Query):
            return False, ["Only SELECT queries are allowed."]

        if not isinstance(tree, exp.Select):
            return False, ["Only SELECT queries are allowed."]

        # STEP 4: Reject modification and DDL operations.
        forbidden = (
            exp.Insert,
            exp.Update,
            exp.Delete,
            exp.Drop,
            exp.Create,
            exp.Alter,
            exp.TruncateTable,
            exp.Merge,
        )

        for node in tree.walk():

            if isinstance(node, forbidden):
                errors.append(
                    f"Forbidden SQL operation: {type(node).__name__}"
                )

        if errors:
            return False, errors

        # STEP 5: Identify tables and aliases.
        table_aliases = {}
        used_tables = set()

        for table in tree.find_all(exp.Table):

            table_name = table.name.lower()
            alias = table.alias or table_name

            if table_name not in self.tables:
                errors.append(
                    f"Unknown table: {table_name}"
                )
                continue

            table_aliases[alias.lower()] = table_name
            used_tables.add(table_name)

        if errors:
            return False, errors

        # STEP 6: Validate column references.
        for column in tree.find_all(exp.Column):

            column_name = column.name.lower()

            if column_name == "*":
                continue

            qualifier = column.table.lower()

            if qualifier:

                table_name = table_aliases.get(qualifier)

                if not table_name:
                    errors.append(
                        f"Unknown table alias: {qualifier}"
                    )
                    continue

                if column_name not in self._get_columns(table_name):
                    errors.append(
                        f"Unknown column: "
                        f"{table_name}.{column_name}"
                    )

            else:

                matching_tables = [
                    table for table in used_tables
                    if column_name in self._get_columns(table)
                ]

                if not matching_tables:
                    errors.append(
                        f"Unknown column: {column_name}"
                    )

        if errors:
            return False, errors

        # STEP 7: Validate JOIN conditions.
        for join in tree.find_all(exp.Join):

            on_condition = join.args.get("on")

            if on_condition is None:
                errors.append(
                    "JOIN without an ON condition is not allowed."
                )
                continue

            equalities = list(
                on_condition.find_all(exp.EQ)
            )

            if not equalities:
                errors.append(
                    "JOIN must contain a valid foreign-key condition."
                )
                continue

            for equality in equalities:

                left = equality.this
                right = equality.expression

                if not isinstance(left, exp.Column):
                    errors.append(
                        "Invalid JOIN condition."
                    )
                    continue

                if not isinstance(right, exp.Column):
                    errors.append(
                        "Invalid JOIN condition."
                    )
                    continue

                left_table = table_aliases.get(
                    left.table.lower()
                )

                right_table = table_aliases.get(
                    right.table.lower()
                )

                if not left_table or not right_table:
                    errors.append(
                        "JOIN columns must use valid table aliases."
                    )
                    continue

                pair = (
                    left_table,
                    left.name.lower(),
                    right_table,
                    right.name.lower()
                )

                if pair not in self.valid_join_pairs:
                    errors.append(
                        f"Invalid JOIN relationship: "
                        f"{left_table}.{left.name} = "
                        f"{right_table}.{right.name}"
                    )

        if errors:
            return False, errors

        return True, ["SQL query passed validation."]


if __name__ == "__main__":

    validator = SQLValidator()

    test_sql = """
    SELECT DISTINCT c.client_id
    FROM client AS c
    JOIN disp AS d
        ON c.client_id = d.client_id
    JOIN account AS a
        ON d.account_id = a.account_id
    JOIN loan AS l
        ON a.account_id = l.account_id;
    """

    test_sql2 = """
        DELETE FROM client;
    """

    test_sql3 = """
        SELECT c.client_id
        FROM client c
        JOIN loan l
        ON c.client_id = l.account_id;
    """

    is_valid, messages = validator.validate(test_sql3)

    print("\nVALIDATION RESULT:")

    print("VALID" if is_valid else "INVALID")

    for message in messages:
        print("-", message)
