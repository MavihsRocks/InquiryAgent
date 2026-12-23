import json
import os
import logging
from pathlib import Path
from dotenv import load_dotenv

from src.app.utils.ollama_utils import is_ollama_available

from langchain_core.documents import Document
from langchain_community.vectorstores import FAISS
from langchain_ollama import OllamaEmbeddings

# Load environment variables from .env file
load_dotenv()

if not is_ollama_available():
    logger.warning("Ollama is not available. Index builder will skip embedding generation.")

PROJECT_ROOT = Path(__file__).resolve().parents[3]

SCHEMA_PATH = PROJECT_ROOT / "src" / "config" / "enriched_schema.json"
INDEX_PATH = PROJECT_ROOT / "src" / "data" / "vector_indexes"

EMBEDDING_MODEL = os.getenv("OLLAMA_EMBEDDING_MODEL", "mxbai-embed-large")
BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

logger = logging.getLogger(__name__)


def load_schema():
    with open(SCHEMA_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


def generate_column_documents(schema):

    documents = []

    for table_name, table_info in schema["tables"].items():

        for column_name, column_info in table_info["columns"].items():

            pk = column_name in table_info["primary_key"].get(
                "columns", []
            )

            fk = any(
                column_name in fk_info.get("columns", [])
                for fk_info in table_info.get("foreign_keys", [])
            )

            content = f"""
                Table: {table_name}
                Table Description: {table_info.get('description', '')}

                Column: {column_name}
                Column Description: {column_info.get('description', '')}

                Data Type: {column_info.get('type')}
                Nullable: {column_info.get('nullable')}
                Primary Key: {pk}
                Foreign Key: {fk}
            """

            documents.append(
                Document(
                    page_content=content.strip(),
                    metadata={
                        "type": "column",
                        "table": table_name,
                        "column": column_name
                    }
                )
            )

    return documents


def generate_relationship_documents(schema):

    documents = []

    for relation in schema.get("relationships", []):

        content = f"""
            Relationship between tables:

            Source Table: {relation['source_table']}
            Source Columns: {relation['source_columns']}

            Target Table: {relation['target_table']}
            Target Columns: {relation['target_columns']}

            Relationship:
            {relation['source_table']}.{relation['source_columns']}
            references
            {relation['target_table']}.{relation['target_columns']}
        """

        documents.append(
            Document(
                page_content=content.strip(),
                metadata={
                    "type": "relationship",
                    "source_table": relation["source_table"],
                    "target_table": relation["target_table"]
                }
            )
        )

    return documents


def write_documents_to_text(column_docs, relationship_docs, output_path):

    OUTPUT_DIR = Path(output_path)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_DIR / "column_documents.txt", "w", encoding="utf-8") as f:
        for i, doc in enumerate(column_docs, 1):
            f.write(f"--- Column Document {i} ---\n")
            f.write(f"Table: {doc.metadata.get('table')}\n")
            f.write(f"Column: {doc.metadata.get('column')}\n")
            f.write(f"Content: {doc.page_content}\n")
            f.write("\n")

    with open(OUTPUT_DIR / "relationship_documents.txt", "w", encoding="utf-8") as f:
        for i, doc in enumerate(relationship_docs, 1):
            f.write(f"--- Relationship Document {i} ---\n")
            f.write(f"Source Table: {doc.metadata.get('source_table')}\n")
            f.write(f"Target Table: {doc.metadata.get('target_table')}\n")
            f.write(f"Content: {doc.page_content}\n")
            f.write("\n")

    print(f"Documents written to: {OUTPUT_DIR}")


def build_index():

    schema = load_schema()

    column_docs = generate_column_documents(schema)
    relationship_docs = generate_relationship_documents(schema)

    documents = column_docs + relationship_docs

    # print(f"Column documents: {len(column_docs)}")
    # print(f"Relationship documents: {len(relationship_docs)}")

    write_documents_to_text(column_docs, relationship_docs, "src/app/data/processed")

    embeddings = OllamaEmbeddings(
        model=EMBEDDING_MODEL,
        base_url=BASE_URL
    )

    vector_store = FAISS.from_documents(
        documents,
        embeddings
    )

    INDEX_PATH.mkdir(parents=True, exist_ok=True)

    vector_store.save_local(str(INDEX_PATH))

    print(f"FAISS index saved at: {INDEX_PATH}")


if __name__ == "__main__":
    build_index()
