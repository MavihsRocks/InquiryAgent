# Searches the existing FAISS index for column documents.
# Uses keyword overlap to rerank the vector-search candidates.
# Falls back to vector ranking if there are no keyword matches.
# Selects the most relevant columns.
# Retrieves declared relationships between the selected tables.
# Produces schema context ready for the SQL-generation LLM.

    
import json
import os
import re
from pathlib import Path
from collections import Counter
import warnings
from dotenv import load_dotenv

load_dotenv()

warnings.filterwarnings(
    "ignore",
    message=r".*langchain-community.*sunset.*",
    category=DeprecationWarning,
)


from langchain_community.vectorstores import FAISS
from langchain_ollama import OllamaEmbeddings

from src.app.rag.relationship_graph import RelationshipGraph


PROJECT_ROOT = Path(__file__).resolve().parents[3]

SCHEMA_PATH = PROJECT_ROOT / "src" / "config" / "enriched_schema.json"
INDEX_PATH = PROJECT_ROOT / "src" / "data" / "vector_indexes"

EMBEDDING_MODEL = os.getenv("OLLAMA_EMBEDDING_MODEL", "mxbai-embed-large")

VECTOR_K = int(os.getenv("VECTOR_K", 20))
FINAL_COLUMN_K = int(os.getenv("FINAL_COLUMN_K", 12))
SEARCH_FETCH_K = int(os.getenv("SEARCH_FETCH_K", 100))

STOP_WORDS = {
    "the", "a", "an", "of", "for", "to", "in", "on",
    "with", "show", "get", "find", "give", "me",
    "all", "list", "what", "which", "who", "are",
    "is", "was", "were", "and", "or", "by", "from"
}


def load_schema():
    with open(SCHEMA_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


def load_vector_store():
    embeddings = OllamaEmbeddings(
        model=EMBEDDING_MODEL,
        base_url="http://localhost:11434"
    )

    return FAISS.load_local(
        str(INDEX_PATH),
        embeddings,
        allow_dangerous_deserialization=True
    )


def tokenize(text):
    words = re.findall(r"[a-zA-Z0-9_]+", text.lower())
    return [word for word in words if word not in STOP_WORDS]


def calculate_keyword_score(question, document):
    question_tokens = set(tokenize(question))
    document_tokens = set(tokenize(document))

    if not question_tokens:
        return 0

    return len(question_tokens.intersection(document_tokens))


def retrieve_columns(question, vector_store):
    # Fetch more candidates because the index also contains
    # relationship documents.
    results = vector_store.similarity_search_with_score(
        question,
        k=SEARCH_FETCH_K
    )

    candidates = []

    for document, distance in results:
        if document.metadata.get("type") != "column":
            continue

        keyword_score = calculate_keyword_score(
            question,
            document.page_content
        )

        candidates.append({
            "document": document,
            "keyword_score": keyword_score,
            "vector_distance": float(distance)
        })

    # Prefer candidates with keyword matches.
    matched = [
        item for item in candidates
        if item["keyword_score"] > 0
    ]

    if matched:
        candidates = matched

    # Higher keyword score is better.
    # Lower FAISS distance is better.
    candidates.sort(
        key=lambda item: (
            -item["keyword_score"],
            item["vector_distance"]
        )
    )

    selected = candidates[:FINAL_COLUMN_K]

    return [item["document"] for item in selected]


def retrieve_relationships(selected_tables, schema):
    relationships = []

    for relation in schema.get("relationships", []):
        source = relation.get("source_table")
        target = relation.get("target_table")

        if source in selected_tables and target in selected_tables:
            relationships.append(relation)

    return relationships


def build_schema_context_without_relationshipgraph(question):
    schema = load_schema()
    vector_store = load_vector_store()

    column_documents = retrieve_columns(
        question,
        vector_store
    )

    selected_tables = {
        document.metadata["table"]
        for document in column_documents
    }

    relationships = retrieve_relationships(
        selected_tables,
        schema
    )

    context = []

    context.append("RELEVANT DATABASE SCHEMA")
    counter = 1

    for table_name in sorted(selected_tables):
        table_info = schema["tables"][table_name]

        context.append(f"\n{counter}. TABLE: {table_name}")
        counter = counter + 1
        context.append(
            f"DESCRIPTION: {table_info.get('description', '')}"
        )

        col_counter = 1
        for document in column_documents:
            if document.metadata["table"] == table_name:
                context.append(f"{col_counter}. {document.page_content}")
                col_counter = col_counter + 1

    context.append("\n\n\nTABLE RELATIONSHIPS")

    for relation in relationships:
        context.append(
            f"{relation['source_table']}."
            f"{relation['source_columns']} REFERENCES "
            f"{relation['target_table']}."
            f"{relation['target_columns']}"
        )

    return "\n".join(context)


def build_schema_context(question):

    schema = load_schema()
    vector_store = load_vector_store()

    # STEP 1: Retrieve relevant columns using FAISS.
    column_documents = retrieve_columns(
        question,
        vector_store
    )

    selected_tables = {
        document.metadata["table"]
        for document in column_documents
    }

    if not selected_tables:
        return "No relevant database tables found."

    # STEP 2: Expand selected tables using relationship graph.
    relationship_graph = RelationshipGraph(schema)

    expanded_schema = relationship_graph.get_expanded_schema(
        sorted(selected_tables)
    )

    expanded_tables = expanded_schema["tables"]
    expanded_tables = [
        table for table in expanded_tables
        if table in schema["tables"]
    ]
    join_conditions = expanded_schema["join_conditions"]

    # STEP 3: Identify all columns required for JOINs.
    required_columns = {
        table: set()
        for table in expanded_tables
    }

    for item in join_conditions:

        relation = item["relationship"]

        source = relation["source_table"]
        target = relation["target_table"]

        for column in relation["source_columns"]:
            required_columns[source].add(column)

        for column in relation["target_columns"]:
            required_columns[target].add(column)

    # STEP 4: Organize retrieved columns by table.
    retrieved_columns = {}

    for document in column_documents:

        table = document.metadata["table"]

        column = document.metadata.get("column")

        if not column:
            continue

        retrieved_columns.setdefault(
            table, {}
        )[column] = document.page_content

    # STEP 5: Build the final schema context.
    context = []

    context.append("RELEVANT DATABASE SCHEMA")
    context.append(
        f"DATABASE: {schema.get('database', '')}"
    )
    context.append(
        f"SCHEMA: {schema.get('schema', '')}"
    )

    counter = 1

    for table_name in expanded_tables:

        table_info = schema["tables"][table_name]

        context.append(f"\n{counter}. TABLE: {table_name}")
        counter += 1

        context.append(
            f"DESCRIPTION: {table_info.get('description', '')}"
        )

        context.append("RELEVANT COLUMNS:")

        table_columns = retrieved_columns.get(
            table_name, {}
        )

        displayed_columns = set()

        # Include FAISS-retrieved columns.
        for column_name, description in table_columns.items():

            context.append(
                f"-00 {description}0000"
            )

            displayed_columns.add(column_name)

        # Include missing FK columns required for JOINs.
        for column_name in sorted(
            required_columns[table_name]
        ):

            if column_name in displayed_columns:
                continue

            column_info = table_info.get(
                "columns", {}
            ).get(column_name)

            if column_info:

                context.append(
                    f"- {column_name}: "
                    f"{column_info.get('description', '')} "
                    f"(Type: {column_info.get('type', '')})"
                )
            else:
                context.append(
                    f"- {column_name} (Required for JOIN)"
                )

    # STEP 6: Add explicit relationship information.
    context.append("\n\nTABLE RELATIONSHIPS")

    for item in join_conditions:

        context.append(
            f"- {item['left_table']} "
            f"JOIN {item['right_table']} "
            f"ON {item['condition']}"
        )

    # STEP 7: Give the LLM clear instructions.
    context.append(
        "\n\nSCHEMA USAGE INSTRUCTIONS"
    )

    context.append(
        "- Use only the tables and columns listed above."
    )

    context.append(
        "- Use the provided JOIN conditions exactly."
    )

    context.append(
        "- Intermediate tables are mandatory when "
        "required to connect selected tables."
    )

    context.append(
        "- Do not invent foreign-key relationships."
    )

    return "\n".join(context)


if __name__ == "__main__":
    question = "Find clients who have loans"

    result = build_schema_context(question)

    print("\n" + "=" * 60)
    print(result)
    print("=" * 60)
