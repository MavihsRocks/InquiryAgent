from pathlib import Path
import traceback

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from src.app.agent.sql_generator import generate_sql
from src.app.sql.sql_validator import SQLValidator

from src.app.agent.query_executor import execute_sql
from fastapi.encoders import jsonable_encoder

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
    columns: list
    rows: list
    row_count: int
    truncated: bool


@app.get("/")
def home():
    # return FileResponse(FRONTEND_DIR / "index.html")
    # return FileResponse(FRONTEND_DIR / "index_with_sidebar.html")
    return FileResponse(FRONTEND_DIR / "index_with_exec.html")


@app.get("/health")
def health():
    return {"status": "running"}

@app.post("/api/query")
def process_query(request: QueryRequest):

    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty"
        )

    try:
        generated_sql = generate_sql(question)

        if generated_sql.strip() == "CANNOT_ANSWER":
            raise HTTPException(
                status_code=422,
                detail="Unable to answer using the available schema"
            )

        execution_result = execute_sql(generated_sql)
        print (f"Execution Result: {execution_result}")

        return jsonable_encoder({
            "success": True,
            "question": question,
            "sql": generated_sql,
            **execution_result
        })

    except HTTPException:
        raise

    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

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
