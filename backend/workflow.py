"""Order-scoped LangGraph review with read-only tools and a human decision."""
import json
from typing import Literal, TypedDict
from uuid import UUID,uuid4
from datetime import datetime,timezone

import httpx
from fastapi import APIRouter,Depends,HTTPException
from fastapi.encoders import jsonable_encoder
from langchain.tools import tool
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import StateGraph,START,END
from langgraph.types import Command,interrupt
from pydantic import BaseModel,Field,ConfigDict

from .auth import identity
from .strategy import compare
from .db import connect
from .coverage import score,Category
from .audit import analyze
from .entities import extract
from .search import retrieve
from .hybrid import rank,answer,Ask

router=APIRouter(prefix="/cases/{case_id}/workflows",tags=["Workflow"])


class Start(BaseModel):
    reply:Literal["unknown","waiting","declined","overdue"]="unknown"
    model_config=ConfigDict(extra="forbid")
    order:str=Field(min_length=1,max_length=80)
    category:Category="auto"
    question:str=Field(default="",max_length=300)
    nli:bool=False
    use_llm:bool=False


class Decision(BaseModel):
    strategy:str|None=None
    model_config=ConfigDict(extra="forbid")
    decision:Literal["approve","return"]
    note:str=Field(default="",max_length=500)


class State(TypedDict,total=False):
    request:dict
    version:dict
    steps:list
    pages:list
    fields:dict
    checklist:dict
    audit:dict
    retrieval:dict
    plan:dict
    strategies:dict
    verified:bool
    route:str
    actions:list
    decision:dict
    status:str


def snapshot(conn,case_id,user):
    # Serialize approvals and prevent new evidence, revisions or field snapshots
    # from being committed between the version check and the decision.
    case=conn.execute("SELECT id FROM cases WHERE id=%s AND owner_id=%s FOR UPDATE",
                      (case_id,user["id"])).fetchone()
    if not case:
        raise HTTPException(404,"Unknown case")
    docs=conn.execute("SELECT id,filename,pages,digest FROM evidence WHERE case_id=%s ORDER BY id",
                      (case_id,)).fetchall()
    version=conn.execute("""SELECT (SELECT max(revision) FROM reviews WHERE case_id=%s) AS revision,
                        (SELECT max(id) FROM field_snapshots WHERE case_id=%s) AS fields""",
                         (case_id,case_id)).fetchone()
    version["files"]=[[str(d["id"]),d["digest"]] for d in docs]
    return docs,version


def group_pages(docs):
    groups={}
    for doc in docs:
        for page in doc["pages"]:
            ids={i["value"].upper() for i in extract([{**doc,"pages":[page]}])["order_id"]}
            if len(ids)==1:
                group=groups.setdefault(next(iter(ids)),{})
                group.setdefault(str(doc["id"]),dict(id=str(doc["id"]),filename=doc["filename"],pages=[]))["pages"].append(page)
    return {k:list(v.values()) for k,v in groups.items()}


def tick(state,label,**values):
    return dict(steps=state.get("steps",[])+[label],**values)


def choose_plan(state):
    request=state["request"]
    fallback=dict(first="audit",source="Rules")
    if not request["use_llm"]:
        return fallback
    # The local planner may select tool order only. It receives no credentials,
    # cannot change order ID and cannot skip checks or approve the result.
    try:
        with httpx.Client(trust_env=False,timeout=40) as client:
            r=client.post("http://127.0.0.1:11434/api/chat",json={
                "model":"qwen2.5:1.5b","stream":False,"format":"json",
                "options":{"temperature":0,"num_predict":60},
                "messages":[{"role":"system","content":'Choose the first tool. Use {"first":"audit"} for disputes about contradictions or {"first":"coverage"} for missing evidence.'},
                            {"role":"user","content":request["question"] or request["category"]}]})
            r.raise_for_status()
            first=json.loads(r.json()["message"]["content"])["first"]
            if first in ("audit","coverage"):
                return dict(first=first,source="Local Ollama")
    except (httpx.HTTPError,ValueError,KeyError,TypeError):
        pass
    return dict(first="audit",source="Rules · planner unavailable")


def build_graph(conn,case_id,user,docs):
    by_page={(d["id"],p["number"]):p["text"] for d in docs for p in d["pages"]}
    @tool
    def extract_fields()->dict:
        """Extract candidate values and exact source references for the selected order."""
        return {key:v for key,v in extract(docs).items() if v}

    @tool
    def inspect_records(nli:bool)->dict:
        """Check timeline, payment and statement consistency."""
        return analyze(docs,nli)

    @tool
    def checklist(category:str)->dict:
        """Score order-specific documentation and list the missing evidence."""
        return score(docs,category)["orders"][0]

    @tool
    def search_evidence(question:str,use_llm:bool)->dict:
        """Retrieve passages for one authorized order and cite document pages."""
        q=Ask(query=question,limit=3,use_llm=use_llm)
        found=retrieve(case_id,q,user,None)
        rows=[r for r in found["results"] if (str(r["document_id"]),r["page"]) in by_page]
        return jsonable_encoder(answer(q,rank(question,rows)))

    def inventory(s):
        return tick(s,"Document selection",pages=[dict(document_id=k,page=n) for k,n in by_page])

    def extraction(s):
        return tick(s,"Field extraction",fields=extract_fields.invoke({}))

    def supervisor(s):
        return tick(s,"Supervisor",plan=choose_plan(s))

    def audit(s):
        return tick(s,"Contradiction checks",audit=inspect_records.invoke({"nli":s["request"]["nli"]}))

    def coverage(s):
        return tick(s,"Evidence checklist",checklist=checklist.invoke({"category":s["request"]["category"]}))

    def retrieval(s):
        q=s["request"]["question"]
        if not q:
            q="What is the delivery date?" if s["checklist"]["category"]=="delivery" else "How much did I pay?"
        result=search_evidence.invoke({"question":q,"use_llm":s["request"]["use_llm"]})
        return tick(s,"Hybrid retrieval",retrieval=dict(question=q,**result))

    def verify(s):
        hits=s["retrieval"]["results"]
        refs=[(str(r["document_id"]),r["page"],r["text"]) for r in hits]
        for check in s["audit"]["checks"]:
            refs.extend((r["document_id"],r["page"],r["quote"]) for r in check["sources"])
        for candidates in s["fields"].values():
            for candidate in candidates:
                refs.extend((r["document_id"],r["page"],r["quote"]) for r in candidate["sources"])
        clean=lambda v:" ".join(v.split())
        verified=bool(refs and hits) and all((d,n) in by_page and clean(t) and
                  clean(t) in clean(by_page[d,n]) for d,n,t in refs)
        unresolved=s["retrieval"]["status"] in ("insufficient","conflict") or any(
            item["status"]=="conflict" or item.get("prediction",{}).get("label")=="contradiction"
            for item in s["audit"]["checks"])
        route="investigate" if unresolved or not verified else "collect" if s["checklist"]["score"]<100 else "summarize"
        return tick(s,"Source verification",verified=verified,route=route)

    def investigate(s):
        remedies={
            "payment":"Reconcile the amount paid with the invoice, including any fees or discounts.",
            "timing":"Confirm the earliest report date and ask the seller which deadline it applied.",
            "delivery":"Compare the delivery receipt with carrier tracking before calculating a deadline.",
            "complaint":"Establish the first complaint date using the earliest timestamped message.",
            "window":"Identify the policy version that applied when the order was placed.",
            "nli":"Check whether a later support decision superseded the earlier statement."
        }
        actions=[]
        for check in s["audit"]["checks"]:
            if check["status"]=="conflict" or check.get("prediction",{}).get("label")=="contradiction":
                action=remedies.get(check["code"],"Review the original records for this discrepancy.")
                if action not in actions:
                    actions.append(action)
        if s["retrieval"]["status"]=="conflict":
            actions.append("Resolve the competing values in the cited passages.")
        return tick(s,"Conflict review",actions=actions)

    def collect(s):
        return tick(s,"Missing evidence review",actions=["Collect the missing or incomplete records for this order."])

    def summarize(s):
        return tick(s,"Complete checklist review",actions=["Confirm that the cited evidence is current before using this plan."])

    def resolve(s):
        actions=s["actions"]+list(s["checklist"]["actions"])
        if not s["verified"]:
            actions.insert(0,"Check the original source pages. A text reference could not be verified.")
        if s["retrieval"]["status"]=="insufficient":
            actions.insert(0,"Locate direct evidence for the question or narrow its wording.")
        if not actions:
            actions.append("Compare the cited pages with the originals and confirm the policy version.")
        return tick(s,"Resolution plan",actions=actions,status="awaiting_review")

    def compare_options(s):
        return tick(s,"Compare resolution options",strategies=compare(s))

    def human(s):
        decision=interrupt(dict(order=s["request"]["order"],route=s["route"],actions=s["actions"]))
        return tick(s,"Human decision",decision=decision)

    def approve(s):
        return tick(s,"Plan approved",status="approved")

    def send_back(s):
        return tick(s,"Returned for revision",status="returned")

    graph=StateGraph(State)
    for name,node in {"documents":inventory,"extract":extraction,"supervisor":supervisor,
                      "audit_tool":audit,"coverage_tool":coverage,"retrieve":retrieval,
                      "verify":verify,"investigate":investigate,"collect":collect,"summarize":summarize,"resolve":resolve,"compare_options":compare_options,"human":human,"approve":approve,
                      "send_back":send_back}.items():
        graph.add_node(name,node)
    graph.add_edge(START,"documents")
    graph.add_edge("documents","extract")
    graph.add_edge("extract","supervisor")
    graph.add_conditional_edges("supervisor",lambda s:s["plan"]["first"]+"_tool")
    graph.add_conditional_edges("audit_tool",lambda s:"retrieve" if "checklist" in s else "coverage_tool")
    graph.add_conditional_edges("coverage_tool",lambda s:"retrieve" if "audit" in s else "audit_tool")
    graph.add_edge("retrieve","verify")
    graph.add_conditional_edges("verify",lambda s:s["route"])
    for route in ("investigate","collect","summarize"):
        graph.add_edge(route,"resolve")
    graph.add_edge("resolve","compare_options")
    graph.add_edge("compare_options","human")
    graph.add_conditional_edges("human",lambda s:"approve" if s["decision"]["decision"]=="approve" else "send_back")
    graph.add_edge("approve",END)
    graph.add_edge("send_back",END)
    return graph.compile(checkpointer=PostgresSaver(conn))


def config(run):
    return {"configurable":{"thread_id":"resolve10-"+str(run)}}


def present(conn,run,version):
    checkpoint=PostgresSaver(conn).get(config(run))
    if not checkpoint:
        raise HTTPException(409,"Workflow checkpoint unavailable")
    state={k:v for k,v in checkpoint["channel_values"].items() if k in State.__annotations__}
    return dict(id=str(run),stale=state["version"]!=version,**state)


@router.get("")
def latest(case_id:UUID,user=Depends(identity)):
    with connect() as conn:
        docs,version=snapshot(conn,case_id,user)
        row=conn.execute("""SELECT id FROM case_workflows WHERE case_id=%s AND owner_id=%s
                         ORDER BY created_at DESC,id DESC LIMIT 1""",(case_id,user["id"])).fetchone()
        return dict(orders=sorted(group_pages(docs)),run=present(conn,row["id"],version) if row else None)


@router.post("",status_code=201)
def start(case_id:UUID,body:Start,user=Depends(identity)):
    from .evaluation import measure
    return measure("workflow",case_id,user,lambda: _start(case_id,body,user))


def _start(case_id,body,user):
    with connect() as conn:
        docs,version=snapshot(conn,case_id,user)
        groups=group_pages(docs)
        order=body.order.strip().upper()
        if order not in groups:
            raise HTTPException(422,"Select an order with a uniquely identified evidence page.")
        run=uuid4()
        conn.execute("INSERT INTO case_workflows(id,case_id,owner_id,created_at) VALUES(%s,%s,%s,clock_timestamp())",(run,case_id,user["id"]))
        request=body.model_dump() | dict(order=order,question=body.question.strip())
        graph=build_graph(conn,case_id,user,groups[order])
        graph.invoke(dict(request=request,version=version,steps=[]),config(run),durability="sync")
        return present(conn,run,version)


@router.post("/{run}/decision")
def decide(case_id:UUID,run:UUID,body:Decision,user=Depends(identity)):
    with connect() as conn:
        docs,version=snapshot(conn,case_id,user)
        row=conn.execute("""SELECT id FROM case_workflows WHERE case_id=%s AND owner_id=%s
                           ORDER BY created_at DESC,id DESC LIMIT 1""",(case_id,user["id"])).fetchone()
        if not row or row["id"]!=run:
            raise HTTPException(404,"Unknown or superseded run")
        state=present(conn,run,version)
        if state["stale"] or state["status"]!="awaiting_review":
            raise HTTPException(409,"This run changed or already has a decision. Refresh and start a new run.")
        if body.decision=="approve" and not state["verified"]:
            raise HTTPException(409,"Source verification failed. Return this plan for revision.")
        if body.decision=="return" and not body.note.strip():
            raise HTTPException(422,"Explain what needs revision.")
        graph=build_graph(conn,case_id,user,group_pages(docs)[state["request"]["order"]])
        result=body.model_dump() | dict(at=datetime.now(timezone.utc).isoformat())
        if body.decision=="approve" and state.get("strategies"):
            options=state["strategies"]
            choice=body.strategy or options["recommended"]
            if choice not in {o["key"] for o in options["options"] if o["enabled"]}:
                raise HTTPException(422,"Select an available strategy.")
            result["strategy"]=choice
        else:
            result["strategy"]=None
        graph.invoke(Command(resume=result),config(run),durability="sync")
        return present(conn,run,version)
