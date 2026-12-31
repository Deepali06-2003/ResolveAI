"""Account-scoped operational measurements. Never store question or answer text here."""
import logging
import time
from statistics import median
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from .auth import identity
from .db import connect

router=APIRouter(tags=["Evaluation"])


def measure(operation,case_id,user,call):
    start=time.perf_counter()
    result=None
    outcome="server error"
    try:
        result=call()
        outcome=result["status"]
        return result
    except HTTPException as error:
        outcome="request rejected" if error.status_code<500 else "service unavailable"
        raise
    finally:
        elapsed=(time.perf_counter()-start)*1000
        try:
            item=result or {}
            answer=item.get("retrieval",item)
            count=len(answer["results"]) if "results" in answer else None
            with connect() as conn:
                conn.execute("""INSERT INTO evaluations
                    (case_id,owner_id,run_id,operation,outcome,elapsed_ms,passages,verdict,strategy)
                    SELECT id,owner_id,%s,%s,%s,%s,%s,%s,%s FROM cases WHERE id=%s AND owner_id=%s""",
                    (item.get("id"),operation,outcome,elapsed,count,
                     answer.get("validation",{}).get("verdict"),item.get("strategies",{}).get("recommended"),
                     case_id,user["id"]))
        except Exception:
            logging.getLogger(__name__).warning("Evaluation record unavailable")


class Feedback(BaseModel):
    model_config=ConfigDict(extra="forbid")
    rating:Literal["helpful","unclear","irrelevant","missing evidence"]


@router.put("/cases/{case_id}/workflows/{run}/feedback")
def rate(case_id:UUID,run:UUID,body:Feedback,user=Depends(identity)):
    from .workflow import snapshot,present
    with connect() as conn:
        _,version=snapshot(conn,case_id,user)
        row=conn.execute("""SELECT id FROM case_workflows WHERE case_id=%s AND owner_id=%s
                            ORDER BY created_at DESC,id DESC LIMIT 1""",(case_id,user["id"])).fetchone()
        if not row or row["id"]!=run:
            raise HTTPException(404,"Unknown or superseded review")
        if present(conn,run,version)["stale"]:
            raise HTTPException(409,"Refresh the evidence review first.")
        result=conn.execute("""UPDATE evaluations SET rating=%s,rated_at=clock_timestamp()
               WHERE case_id=%s AND owner_id=%s AND run_id=%s AND strategy IS NOT NULL RETURNING rating,rated_at""",
               (body.rating,case_id,user["id"],run)).fetchone()
        if not result:
            raise HTTPException(409,"Start a new review to enable feedback.")
        return result


def summary(rows):
    measured=sorted(r["elapsed_ms"] for r in rows)
    ratings=[r["rating"] for r in rows if r["rating"]]
    retrieved=[r["passages"] for r in rows if r["passages"] is not None]
    return dict(total=len(rows),median_ms=round(median(measured),1) if measured else None,
                p95_ms=round(measured[(95*len(measured)-1)//100],1) if measured else None,
                failed=sum(r["outcome"] in ("service unavailable","server error") for r in rows),
                rejected=sum(r["outcome"]=="request rejected" for r in rows),
                retrieved=sum(n>0 for n in retrieved),retrievals=len(retrieved),
                helpful=ratings.count("helpful"),rated=len(ratings))


@router.get("/evaluations")
def history(user=Depends(identity)):
    with connect() as conn:
        rows=conn.execute("""SELECT e.case_id,e.recorded_at,e.operation,e.outcome,e.elapsed_ms,
                 e.passages,e.verdict,e.strategy,e.rating,e.rated_at
                 FROM evaluations e JOIN cases c ON c.id=e.case_id AND c.owner_id=e.owner_id
                 WHERE e.owner_id=%s ORDER BY e.id DESC LIMIT 200""",(user["id"],)).fetchall()
    return dict(rows=rows,metrics={op:summary([r for r in rows if r["operation"]==op])
                                  for op in ("ask","workflow")})
