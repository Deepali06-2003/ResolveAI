"""Transparent, order-scoped checklist. Each requirement receives credit once."""
from collections import defaultdict
from datetime import datetime,timezone
from typing import Literal
from uuid import UUID
import re

from fastapi import APIRouter,Depends,HTTPException
from .auth import identity
from .audit import analyze,ref
from .entities import extract
from .evidence import documents

router=APIRouter(prefix="/cases/{case_id}",tags=["Evidence checklist"])
Category=Literal["auto","damage","refund","billing","delivery","general"]

WEIGHTS={
    "damage":dict(invoice=25,delivery=15,damage=25,policy=15,payment=20),
    "refund":dict(invoice=15,payment=25,refund=25,decision=20,policy=15),
    "billing":dict(invoice=30,payment=35,billing=20,decision=15),
    "delivery":dict(invoice=20,payment=15,tracking=30,delivery_issue=20,decision=15),
    "general":dict(invoice=25,payment=25,contact=25,decision=25),
}
ITEMS={
    "invoice":("Purchase invoice","Add an invoice with its number and total."),
    "payment":("Separate payment proof","Add a payment receipt with the amount and currency."),
    "delivery":("Delivery date","Add a delivery record with the actual delivery date."),
    "damage":("Dated damage report","Add a dated message describing the damaged item."),
    "policy":("Policy window","Add the applicable policy with a reporting or refund window in days."),
    "refund":("Dated refund request","Add a dated refund request or follow-up."),
    "decision":("Seller response","Add the seller's response or decision."),
    "billing":("Dated billing complaint","Add a dated message explaining the incorrect charge."),
    "tracking":("Shipment record","Add the tracking number and shipment status."),
    "delivery_issue":("Dated delivery complaint","Add a dated missing or delayed delivery report."),
    "contact":("Dated complaint","Add the first dated support message."),
}
ISSUES={
    "damage":r"\b(damaged|broken|cracked|defective|shattered)\b",
    "billing":r"\b(overcharged|charged twice|duplicate charge|incorrect charge|wrong amount|double charged)\b",
    "refund":r"\b(refund requested|refund delayed|refund pending|refund not received|refund request|request(?:ed|ing)? (?:a |my )?refund|waiting for (?:a |my )?refund)\b",
    "delivery":r"\b(not delivered|never arrived|missing parcel|delivery delayed|late delivery|not received my order|did not arrive)\b"
}
TITLES=dict(damage="Damaged product",billing="Billing dispute",refund="Refund delay",
            delivery="Delivery problem",general="General complaint")


def page_facts(doc,page):
    text=page["text"]
    fields=extract([{**doc,"pages":[page]}])
    ids={r["value"].upper() for r in fields["order_id"]}
    hits={}
    flags=[]
    if page.get("truncated"):
        flags.append("Truncated text")
    if "\ufffd" in text or sum(c.isalnum() for c in text)<12:
        flags.append("Sparse or garbled text")
    def hit(key,quote,complete=True):
        if not quote:
            return
        status="present" if complete and not flags else "partial"
        if key not in hits or status=="present":
            hits[key]=dict(status=status,source=ref(doc,page,quote),flags=flags.copy())

    def match(expr):
        return next((line.strip() for line in text.splitlines() if re.search(expr,line,re.I)),None)

    if fields["invoice_id"]:
        hit("invoice",fields["invoice_id"][0]["sources"][0]["quote"],bool(fields["amount"] and fields["currency"]))
    receipt=match(r"^\s*(payment receipt|transaction receipt|payment confirmation)\b")
    if receipt and not fields["invoice_id"]:
        amount=fields["amount"]
        hit("payment",receipt+(" · "+amount[0]["sources"][0]["quote"] if amount else ""),
            bool(amount and fields["currency"] and not re.search(r"\b(failed|pending|cancelled)\b",text,re.I)))
    if fields["delivery_date"]:
        quote=fields["delivery_date"][0]["sources"][0]["quote"]
        if not re.search(r"\b(not|expected|estimated|promised|never)\b",quote,re.I):
            hit("delivery",quote)
    if fields["replacement_window_days"]:
        hit("policy",fields["replacement_window_days"][0]["sources"][0]["quote"])
    refund_policy=match(r"\brefunds? (?:within|window:?)\s+\d{1,3}\s+(?:business |calendar )?days?\b")
    if refund_policy:
        hit("refund_policy",refund_policy)
    dated=bool(fields["complaint_date"])
    contact=match(r"^(?:customer|complaint|first report|reported|support ticket)\b")
    if contact:
        hit("contact",contact,dated)
    categories=[]
    for key,pattern in ISSUES.items():
        line=match(pattern)
        if line and not re.search(r"\b(not damaged|not broken|no duplicate charge|not overcharged)\b",line,re.I):
            categories.append(key)
            hit("delivery_issue" if key=="delivery" else key,line,dated)
    decision=match(r"^(?:support|seller|merchant)\s*:\s*\S|(?:replacement|refund|exchange)\s+(?:was\s+)?(?:approved|rejected|refused|denied|granted)\b")
    hit("decision",decision)
    tracking=match(r"\b(?:tracking (?:id|number)|awb)\s*[:#]?\s*[a-z0-9-]*\d")
    hit("tracking",tracking,bool(match(r"\b(in transit|out for delivery|delivered|delayed|dispatched)\b")))
    return ids,hits,flags,categories


def score(docs,category="auto",order=None):
    grouped=defaultdict(list)
    excluded=[]
    for doc in docs:
        for page in doc["pages"]:
            ids,hits,flags,categories=page_facts(doc,page)
            source=ref(doc,page,page["text"])
            if len(ids)!=1:
                excluded.append(dict(reason="Ambiguous order" if ids else "No recognized order ID",source=source))
                continue
            grouped[next(iter(ids))].append((source,hits,flags,categories))
    if order and order.upper() not in grouped:
        raise HTTPException(404,"Order not found in this case")
    audit=analyze(docs,False)
    results=[]
    for key,records in sorted(grouped.items()):
        if order and order.upper()!=key:
            continue
        hints=sorted(set(c for _,_,_,cats in records for c in cats))
        suggested=hints[0] if len(hints)==1 else "general"
        selected=suggested if category=="auto" else category
        items=[]
        relevant=set()
        for name,weight in WEIGHTS[selected].items():
            label,action=ITEMS[name]
            lookup=name
            if name=="policy" and selected=="refund":
                lookup="refund_policy"
                label="Refund policy"
                action="Add the refund window in days."
            matches=[hits[lookup] for _,hits,_,_ in records if lookup in hits]
            matches.sort(key=lambda m:m["status"]!="present")
            status=matches[0]["status"] if matches else "missing"
            points=weight*{"present":1,"partial":.5,"missing":0}[status]
            for m in matches:
                relevant.add((m["source"]["document_id"],m["source"]["page"]))
            if status=="partial":
                action="Check the original and upload a clearer or more complete page. "+action
            items.append(dict(key=name,label=label,weight=weight,points=points,status=status,
                              sources=matches,action=action if status!="present" else None))
        warnings=[x for x in audit["checks"] if x["order"]==key and x["status"]=="conflict"]
        actions=[i["action"] for i in sorted(items,key=lambda i:i["points"]-i["weight"]) if i["action"]]
        if warnings:
            actions.insert(0,"Review conflicting records in Check for contradictions.")
        pages=[dict(source=s,quality=flags or ["No basic text flags"],
                    relevance="Checklist match" if (s["document_id"],s["page"]) in relevant else "No checklist match")
               for s,_,flags,_ in records]
        results.append(dict(order=key,category=selected,title=TITLES[selected],suggested=suggested,
                            indicators=hints,score=sum(i["points"] for i in items),items=items,
                            conflicts=warnings,actions=actions,pages=pages))
    return dict(version="coverage-v1",orders=results,excluded=excluded,
                generated_at=datetime.now(timezone.utc).isoformat())


@router.get("/coverage")
def coverage(case_id: UUID,category: Category="auto",order: str|None=None,user=Depends(identity)):
    return dict(case_id=str(case_id),**score(documents(case_id,user),category,order))
