from contextlib import asynccontextmanager
from uuid import UUID
from fastapi import FastAPI, Depends, Request
from fastapi.exceptions import RequestValidationError
from backend.auth import router, identity
from fastapi.responses import FileResponse, JSONResponse
import psycopg
from backend import db
from backend.rules import Case, review


@asynccontextmanager
async def lifespan(app):
    db.initialize()
    yield


app = FastAPI(title="ResolveAI", version="0.20", lifespan=lifespan)
app.include_router(router)
from backend.evidence import evidence_router
app.include_router(evidence_router)
from backend.fields import router as fields_router
app.include_router(fields_router)
from backend.search import router as search_router
app.include_router(search_router)
from backend.hybrid import router as hybrid_router
app.include_router(hybrid_router)
from backend.audit import router as audit_router
app.include_router(audit_router)
from backend.coverage import router as coverage_router
app.include_router(coverage_router)
from backend.workflow import router as workflow_router
app.include_router(workflow_router)
from backend.documents import router as documents_router
app.include_router(documents_router)
from backend.evaluation import router as evaluation_router
app.include_router(evaluation_router)
app.post("/review", dependencies=[Depends(identity)])(review)


@app.exception_handler(RequestValidationError)
async def validation(request: Request, exc):
    # Do not echo invalid passwords in HTTP responses.
    return JSONResponse({"detail": "Check the input fields"}, status_code=422)


from backend.monitor import observe, live, ready
from backend.guard import Guard
app.add_middleware(Guard)
app.middleware("http")(observe)
app.get("/live")(live)
app.get("/ready")(ready)


@app.exception_handler(psycopg.OperationalError)
async def offline(request, exc):
    return JSONResponse({"detail": "Database unavailable"}, status_code=503)


@app.get("/")
def dashboard():
    return FileResponse(db.ROOT / "index.html")


@app.get("/health")
def health():
    with db.connect() as conn:
        conn.execute("SELECT 1 FROM reviews LIMIT 1")
    return {"database": "ready"}


@app.post("/cases", status_code=201)
def create_case(case: Case, user=Depends(identity)):
    return db.save(case, user["id"])


@app.post("/cases/{case_id}/reviews", status_code=201)
def add_review(case_id: UUID, case: Case, user=Depends(identity)):
    return db.save(case, user["id"], case_id)


@app.get("/cases/{case_id}")
def get_case(case_id: UUID, user=Depends(identity)):
    with db.connect() as conn:
        return db.history(conn, case_id, user["id"])


@app.get("/cases")
def recent_cases(user=Depends(identity)):
    with db.connect() as conn:
        return conn.execute("""
            SELECT case_id,revision,created_at,result->>'status' AS status,
              (SELECT count(*) FROM evidence e WHERE e.case_id=latest.case_id) AS documents,
              (SELECT coalesce(sum(jsonb_array_length(e.pages)),0) FROM evidence e WHERE e.case_id=latest.case_id) AS pages,
              (SELECT count(*) FROM case_workflows w WHERE w.case_id=latest.case_id) AS runs
            FROM (SELECT DISTINCT ON (case_id) * FROM reviews WHERE case_id IN (SELECT id FROM cases WHERE owner_id=%s)
                  ORDER BY case_id, revision DESC) AS latest
            ORDER BY created_at DESC LIMIT 50
        """, (user["id"],)).fetchall()


@app.get("/examples/{name}")
def example_record(name: str, user=Depends(identity)):
    if name not in ("invoice.pdf", "support.png"):
        return JSONResponse({"detail": "Unknown example"}, status_code=404)
    return FileResponse(db.ROOT / "samples" / name, filename=name)
