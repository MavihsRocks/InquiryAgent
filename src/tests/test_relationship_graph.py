
import json

# from app.rag.relationship_graph import RelationshipGraph
from src.app.rag.relationship_graph import RelationshipGraph


SCHEMA_PATH = "src/config/enriched_schema.json"


def main():

    with open(SCHEMA_PATH, "r", encoding="utf-8") as file:
        schema = json.load(file)

    graph = RelationshipGraph(schema)

    
    # Test 1: Shortest path with semantic ranking.

    path = graph.find_shortest_path(
        "client",
        "loan"
    )

    print("\nTEST 1: SEMANTIC-AWARE SHORTEST PATH")
    print(path)

    expected_path = [
        "client",
        "disp",
        "account",
        "loan"
    ]

    assert path == expected_path, (
        f"Expected {expected_path}, got {path}"
    )


    # Test 2: Expand selected tables.

    result = graph.get_expanded_schema(
        ["client", "loan"]
    )

    print("\nTEST 2: EXPANDED TABLES")
    print(result["tables"])

    assert "client" in result["tables"]
    assert "disp" in result["tables"]
    assert "account" in result["tables"]
    assert "loan" in result["tables"]


    # Test 3: Verify JOIN conditions.

    print("\nTEST 3: JOIN CONDITIONS")

    for condition in result["join_conditions"]:
        print(condition["condition"])

    expected_conditions = [
        "client.client_id = disp.client_id",
        "disp.account_id = account.account_id",
        "account.account_id = loan.account_id"
    ]

    actual_conditions = [
        item["condition"]
        for item in result["join_conditions"]
    ]

    assert actual_conditions == expected_conditions, (
        f"Unexpected JOIN conditions: {actual_conditions}"
    )

    print("\nAll relationship graph tests passed!")



if __name__ == "__main__":
    main()
