# Searches the existing FAISS index for column documents.
# Uses keyword overlap to rerank the vector-search candidates.
# Falls back to vector ranking if there are no keyword matches.
# Selects the most relevant columns.
# Retrieves declared relationships between the selected tables.
# Produces schema context ready for the SQL-generation LLM.

    
import json
import re
from pathlib import Path
from collections import Counter

from langchain_community.vectorstores import FAISS
from langchain_ollama import OllamaEmbeddings


PROJECT_ROOT = Path(__file__).resolve().parents[3]

SCHEMA_PATH = PROJECT_ROOT / "src" / "config" / "enriched_schema.json"
INDEX_PATH = PROJECT_ROOT / "src" / "data" / "vector_indexes"

EMBEDDING_MODEL = "mxbai-embed-large"

VECTOR_K = 20
FINAL_COLUMN_K = 12
SEARCH_FETCH_K = 100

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


def build_schema_context(question):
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

    for table_name in sorted(selected_tables):
        table_info = schema["tables"][table_name]

        context.append(f"\nTABLE: {table_name}")
        context.append(
            f"DESCRIPTION: {table_info.get('description', '')}"
        )

        for document in column_documents:
            if document.metadata["table"] == table_name:
                context.append(document.page_content)

    context.append("\nTABLE RELATIONSHIPS")

    for relation in relationships:
        context.append(
            f"{relation['source_table']}."
            f"{relation['source_columns']} REFERENCES "
            f"{relation['target_table']}."
            f"{relation['target_columns']}"
        )

    return "\n".join(context)


if __name__ == "__main__":
    question = "Find clients who have loans"

    result = build_schema_context(question)

    print("\n" + "=" * 60)
    print(result)
    print("=" * 60)
