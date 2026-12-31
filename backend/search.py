import json
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from .db import connect
from .auth import identity
from .evidence import check_owner
from .embeddings import encoder, MODEL

router=APIRouter(prefix="/cases/{case_id}",tags=["Evidence search"])


class Query(BaseModel):
    query: str = Field(min_length=1,max_length=400)
    limit: int = Field(default=5,ge=1,le=10,strict=True)


def model():
    try:
        return encoder()
    except (FileNotFoundError,ImportError):
        raise HTTPException(503,"Run python setup_model.py and restart the application.")


def index_missing(case_id,user):
    # Calculate embeddings outside the database transaction. The primary key
    # handles simultaneous requests for the same passage without duplicates.
    with connect() as conn:
        check_owner(conn,case_id,user)
        docs=conn.execute("""
            SELECT id,pages FROM evidence e WHERE case_id=%s
            AND NOT EXISTS (SELECT 1 FROM passages p WHERE p.evidence_id=e.id AND p.model=%s)
            ORDER BY id
        """,(case_id,MODEL)).fetchall()
    added=0
    for doc in docs:
        rows=[]
        for page in doc["pages"]:
            if page["text"].strip():
                for i,text in enumerate(model().chunks(page["text"])):
                    rows.append((doc["id"],page["number"],i+1,text,page["method"],MODEL))
        if not rows:
            continue
        vectors=model().encode([r[3] for r in rows])
        with connect() as conn:
            check_owner(conn,case_id,user)
            with conn.cursor() as cur:
                cur.executemany("""INSERT INTO passages
                  (evidence_id,page_number,position,passage,method,model,embedding)
                  VALUES (%s,%s,%s,%s,%s,%s,%s::vector) ON CONFLICT DO NOTHING""",
                  [(*row,json.dumps(v.tolist())) for row,v in zip(rows,vectors)])
                added+=cur.rowcount
    return added


@router.post("/index")
def build(case_id: UUID,user=Depends(identity)):
    added=index_missing(case_id,user)
    with connect() as conn:
        check_owner(conn,case_id,user)
        counts=conn.execute("""SELECT count(*) AS chunks,count(DISTINCT evidence_id) AS documents
            FROM passages JOIN evidence e ON e.id=evidence_id WHERE e.case_id=%s AND model=%s""",
            (case_id,MODEL)).fetchone()
    return dict(**counts,added=added,model=MODEL)


def retrieve(case_id,body,user,limit):
    text=body.query.strip()
    if not text:
        raise HTTPException(422,"Enter a question.")
    with connect() as conn:
        check_owner(conn,case_id,user)
    try:
        query=json.dumps(model().encode([text])[0].tolist())
    except ValueError:
        raise HTTPException(422,"Please shorten the question.")
    added=index_missing(case_id,user)
    with connect() as conn:
        rows=conn.execute("""
          SELECT e.id AS document_id,e.filename,p.page_number AS page,p.position AS chunk,
                 p.method,p.passage AS text,1-(p.embedding <=> %s::vector) AS similarity
          FROM passages p JOIN evidence e ON p.evidence_id=e.id
          JOIN cases c ON c.id=e.case_id
          WHERE c.id=%s AND c.owner_id=%s AND p.model=%s
          ORDER BY similarity DESC,e.id,p.page_number,p.position LIMIT %s
        """,(query,case_id,user["id"],MODEL,limit)).fetchall()
    return dict(results=rows,added=added,model=MODEL)


@router.post("/search")
def search(case_id: UUID,body: Query,user=Depends(identity)):
    return retrieve(case_id,body,user,body.limit)
