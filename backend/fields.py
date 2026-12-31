from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from psycopg.types.json import Jsonb
from .auth import identity
from .db import connect
from .entities import extract, normalize, FIELDS
from .evidence import check_owner

router=APIRouter(prefix="/cases/{case_id}/fields",tags=["Fields"])


class Confirmation(BaseModel):
    model_config=ConfigDict(extra="forbid")
    values: dict[str,str]
    document_ids: list[UUID]
    previous: int | None


def state(conn,case_id,user,lock=False):
    check_owner(conn,case_id,user)
    if lock:
        conn.execute("SELECT id FROM cases WHERE id=%s FOR UPDATE",(case_id,))
    docs=conn.execute("SELECT id,filename,pages FROM evidence WHERE case_id=%s ORDER BY created_at,id",(case_id,)).fetchall()
    latest=conn.execute("SELECT id,created_at,data FROM field_snapshots WHERE case_id=%s ORDER BY id DESC LIMIT 1",(case_id,)).fetchone()
    ids=[str(d["id"]) for d in docs]
    return dict(document_ids=ids,candidates=extract(docs),latest=latest,
                stale=bool(latest and latest["data"]["document_ids"]!=ids))


@router.get("")
def get_fields(case_id: UUID,user=Depends(identity)):
    with connect() as conn:
        return state(conn,case_id,user)


@router.post("",status_code=201)
def confirm(case_id: UUID,body: Confirmation,user=Depends(identity)):
    with connect() as conn:
        current=state(conn,case_id,user,True)
        ids=current["document_ids"]
        if ids!=list(map(str,body.document_ids)) or (current["latest"] or {}).get("id")!=body.previous:
            raise HTTPException(409,"Documents or confirmed fields changed. Reopen the case.")
        if not ids or not body.values or set(body.values)-set(FIELDS):
            raise HTTPException(422,"Choose a case with evidence and at least one field.")
        values={}
        sources={}
        for key,raw in body.values.items():
            try:
                value=normalize(key,raw)
            except ValueError:
                raise HTTPException(422,"Check "+key.replace("_"," "))
            values[key]=value
            sources[key]=next((x["sources"] for x in current["candidates"][key] if x["value"]==value),[])
        data=dict(values=values,sources=sources,document_ids=ids,extractor="rules-v1")
        return conn.execute("INSERT INTO field_snapshots(case_id,data) VALUES (%s,%s) RETURNING id,created_at,data",
                            (case_id,Jsonb(data))).fetchone()
