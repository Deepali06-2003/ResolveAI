"""Compose reviewable correspondence from a single approved order snapshot."""
from datetime import datetime
from hashlib import sha256
from html import escape
from io import BytesIO
import json
import re
from typing import Literal
from uuid import UUID

import pymupdf as pdf
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, StrictBool

from .auth import identity
from .db import connect
from .workflow import snapshot, present

router=APIRouter(prefix="/cases/{case_id}/workflows/{run}/documents",tags=["Documents"])
Remedy=Literal["review","replacement","refund","delivery"]
REQUESTS={"review":"review the decision and explain the available options",
          "replacement":"consider a replacement and confirm the return arrangements",
          "refund":"review my eligibility for a refund and confirm the amount and processing time",
          "delivery":"check the delivery record and confirm the next delivery or collection step"}
FIELDS={"invoice_id":"Invoice reference","amount":"Recorded amount","delivery_date":"Recorded delivery date",
        "complaint_date":"Possible first report date","replacement_window_days":"Reporting window in days"}


class Export(BaseModel):
    model_config=ConfigDict(extra="forbid")
    kind:Literal["letter","email","report"]
    remedy:Remedy
    fingerprint:str
    approved:StrictBool


def line(value):
    return " ".join("".join(c if c.isprintable() else " " for c in str(value)).split())


def compose(state,remedy):
    order=state["request"]["order"]
    check=state["checklist"]
    refs=[]
    facts=[]
    conflicts=[]
    for key,label in FIELDS.items():
        values=state["fields"].get(key,[])
        if len(values)>1:
            conflicts.append(label)
        for item in values:
            src=item["sources"][0]
            ref=f"{line(src['filename'])}, page {src['page']}"
            if ref not in refs:
                refs.append(ref)
            value=line(item["value"])
            if key=="amount":
                symbol=re.search(r"(INR|EUR|USD|Rs\.?|₹|€|\$)\s*\d",src["quote"],re.I)
                if symbol:
                    value=symbol.group(1)+" "+value
            facts.append(f"{label} — {value} [{refs.index(ref)+1}]")
    if not refs:
        src=state["fields"]["order_id"][0]["sources"][0]
        refs.append(f"{line(src['filename'])}, page {src['page']}")
        facts.append(f"Order reference — {order} [1]")
    sources=[f"[{i}] {v}" for i,v in enumerate(refs,1)]
    gaps=[i["action"] for i in check["items"] if i["action"]]
    warning=""
    if conflicts:
        warning="Please reconcile the different values for "+", ".join(conflicts).lower()+" before deciding."
    elif check["conflicts"] or state["route"]=="investigate":
        warning="Please check the records for discrepancies and clarify the basis for your decision."
    request="Please "+REQUESTS[remedy]+"."
    records="\n".join(facts)+"\n\nSource references\n"+"\n".join(sources)
    def message(*parts):
        return "\n\n".join(p for p in parts if p)
    letter=message(f"Complaint regarding order {order}","Dear Customer Support Team,",
        f"I am requesting assistance with order {order}. "+request,
        "I found the following details in my records.\n"+records,warning,
        "Please reply in writing with the applicable policy, any additional documents you need and the expected resolution date.",
        "Thank you for your help.")
    email=message(f"Subject: Escalation request for order {order}","Dear Escalations Team,",
        f"Could a senior reviewer assess order {order}? "+request,warning,
        "References for your review\n"+records,
        "Please confirm who will handle this request and when I can expect an update.","Thank you.")
    approved=datetime.fromisoformat(state["decision"]["at"]).strftime("%d %b %Y, %H:%M UTC")
    actions=[a for a in state["actions"] if a not in gaps and not a.startswith("Collect the missing")]
    sections=[
        ["Review summary",[f"Order {order}  /  {check['title']}",f"Checklist coverage  {check['score']}/100",
                           "Plan approved at "+approved,"Requested action — "+request]],
        ["Evidence",facts],["Source references",sources],
        ["Items to verify",[warning] if warning else ["Compare the extracted values with the original documents."]],
        ["Missing or incomplete records",gaps or ["No gaps identified by this checklist."]],
        ["Recommended next steps",actions+["Review the correspondence and select any supporting files to share."]],
        ["Scope",["Coverage measures document completeness. The seller has not received this report."]]]
    strategy=state.get("strategies")
    if strategy:
        selected=next(o for o in strategy["options"] if o["key"]==state["decision"]["strategy"])
        sections.insert(1,["Selected strategy",[selected["title"],selected["reason"],selected["action"]]])
        sections.insert(-1,["Follow-up plan",[label+" — "+action for label,action in strategy["follow_up"]]])
    content=dict(letter=letter,email=email,report=sections)
    digest=sha256(json.dumps([state["id"],remedy,content],sort_keys=True).encode()).hexdigest()
    return dict(**content,fingerprint=digest)


def current(conn,case_id,run,user,remedy):
    _,version=snapshot(conn,case_id,user)
    row=conn.execute("""SELECT id FROM case_workflows WHERE case_id=%s AND owner_id=%s
                       ORDER BY created_at DESC,id DESC LIMIT 1""",(case_id,user["id"])).fetchone()
    if not row or row["id"]!=run:
        raise HTTPException(404,"Unknown or superseded review.")
    state=present(conn,run,version)
    if state["stale"] or state["status"]!="approved" or not state["verified"]:
        raise HTTPException(409,"Start and approve a current review before exporting.")
    return compose(state,remedy)


def render(sections):
    content="<h1>Case review</h1>"
    for title,lines in sections:
        content+="<h2>"+escape(title)+"</h2>"
        for item in lines:
            safe=re.sub(r'(\S{48})(?=\S)',r'\1 ',line(item))
            content+="<p>"+escape(safe)+"</p>"
    css="""body{font-family:sans-serif;color:#18354a;font-size:11pt;line-height:1.35}
    h1{font-size:26pt;margin:0 0 12pt} h2{color:#126d62;font-size:14pt;margin:14pt 0 5pt}
    p{margin:0 0 5pt}"""
    story=pdf.Story(html=content,user_css=css)
    buf=BytesIO()
    writer=pdf.DocumentWriter(buf)
    page=pdf.paper_rect("a4")
    more=True
    while more:
        device=writer.begin_page(page)
        more,_=story.place(pdf.Rect(40,55,page.width-40,page.height-55))
        story.draw(device)
        writer.end_page()
    writer.close()
    with pdf.open(stream=buf.getvalue(),filetype="pdf") as doc:
        for page in doc:
            page.insert_text((52,34),"RESOLVE AI    /    CASE DOCUMENTS",fontsize=9,color=(.05,.4,.36))
            page.insert_text((52,815),f"PRIVATE     /     LOCAL REVIEW                                     {page.number+1} of {len(doc)}",fontsize=9)
        return doc.tobytes(garbage=4,deflate=True)


@router.get("")
def preview(case_id:UUID,run:UUID,remedy:Remedy="review",user=Depends(identity)):
    with connect() as conn:
        return current(conn,case_id,run,user,remedy)


@router.post("")
def export(case_id:UUID,run:UUID,body:Export,user=Depends(identity)):
    if not body.approved:
        raise HTTPException(422,"Confirm the document before download.")
    with connect() as conn:
        data=current(conn,case_id,run,user,body.remedy)
        if data["fingerprint"]!=body.fingerprint:
            raise HTTPException(409,"Preview changed. Review it again.")
        report=body.kind=="report"
        content=render(data["report"]) if report else data[body.kind]
        name=f"resolve-{body.kind}-{str(run)[:8]}."+("pdf" if report else "txt")
        return Response(content,media_type="application/pdf" if report else "text/plain",
                        headers={"Content-Disposition":f'attachment; filename="{name}"'})
