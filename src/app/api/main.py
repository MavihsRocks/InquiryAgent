from pathlib import Path
import traceback

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from src.app.agent.sql_generator import generate_sql
from src.app.sql.sql_validator import SQLValidator


app = FastAPI(
    title="Banking AI Agent",
    description="Natural Language to SQL Banking Assistant",
    version="1.0.0"
)

validator = SQLValidator()

BASE_DIR = Path(__file__).resolve().parents[3]
FRONTEND_DIR = BASE_DIR / "frontend"

app.mount(
    "/static",
    StaticFiles(directory=FRONTEND_DIR),
    name="static"
)


class QueryRequest(BaseModel):
    question: str


class QueryResponse(BaseModel):
    success: bool
    question: str
    sql: str


@app.get("/")
def home():
    # return FileResponse(FRONTEND_DIR / "index.html")
    return FileResponse(FRONTEND_DIR / "index_with_sidebar.html")


@app.get("/health")
def health():
    return {"status": "running"}

@app.post("/api/query")
def process_query(request: QueryRequest):
    print("STEP 1: API called", flush=True)

    question = request.question.strip()

    print("STEP 2: Calling SQL generator", flush=True)
    generated_sql = generate_sql(question)

    print("STEP 3: SQL generated:", generated_sql, flush=True)

    print("STEP 4: Initializing validator", flush=True)
    validator = SQLValidator()

    print("STEP 5: Validating SQL", flush=True)
    validator.validate(generated_sql)

    print("STEP 6: Completed", flush=True)

    return {
        "success": True,
        "question": question,
        "sql": generated_sql
    }

# @app.post("/api/query", response_model=QueryResponse)
# def process_question(request: QueryRequest):

#     question = request.question.strip()

#     if not question:
#         raise HTTPException(
#             status_code=400,
#             detail="Question cannot be empty."
#         )

#     try:
#         # STEP 1: Generate SQL using the RAG + LLM pipeline.
#         generated_sql = generate_sql(question)

#         if generated_sql == "CANNOT_ANSWER":
#             raise HTTPException(
#                 status_code=422,
#                 detail="The question cannot be answered using the available schema."
#             )

#         # STEP 2: Validate generated SQL.
#         is_valid, messages = validator.validate(generated_sql)

#         if not is_valid:
#             raise HTTPException(
#                 status_code=422,
#                 detail={
#                     "message": "Generated SQL failed validation.",
#                     "errors": messages
#                 }
#             )

#         # STEP 3: Return SQL without executing it.
#         return QueryResponse(
#             success=True,
#             question=question,
#             sql=generated_sql
#         )

#     except HTTPException:
#         raise

#     except Exception as error:
#         raise HTTPException(
#             status_code=500,
#             detail=str(error)
#         )

#     except Exception as e:
#         traceback.print_exc()
#         raise HTTPException(status_code=500, detail=str(e))
