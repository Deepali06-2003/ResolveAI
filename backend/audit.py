"""Read-only case checks. Compare only pages that identify the same order."""
from collections import defaultdict
from datetime import date,datetime,timedelta,timezone
from decimal import Decimal
from itertools import combinations
from uuid import UUID
import re
from fastapi import APIRouter, Depends
from .auth import identity
from .db import connect
from .entities import extract
from .evidence import check_owner
from .inference import classify

router=APIRouter(prefix="/cases/{case_id}",tags=["Evidence checks"])
CLAIM=re.compile(r"\b(replacement|refund|exchange)\b.{0,70}\b(accepted|approved|granted|denied|declined|refused|rejected)\b",re.I)


def ref(doc,page,text):
    return dict(document_id=str(doc["id"]),filename=doc["filename"],page=page["number"],
                method=page["method"],quote=text[:400])


def analyze(docs,use_nli=False):
    groups=defaultdict(list)
    excluded=[]
    for doc in docs:
        for page in doc["pages"]:
            fields=extract([{**doc,"pages":[page]}])
            ids={item["value"].upper() for item in fields["order_id"]}
            if len(ids)!=1:
                excluded.append(dict(reason="Multiple order IDs" if ids else "No recognized order ID",
                                     source=ref(doc,page,page["text"])))
                continue
            groups[next(iter(ids))].append((doc,page,fields))
    checks=[]
    model_status="Not requested" if not use_nli else "No comparable statement pairs"
    pairs=0
    for order,records in sorted(groups.items()):
        def emit(code,status,message,sources,**more):
            checks.append(dict(order=order,code=code,status=status,message=message,sources=sources,**more))

        def facts(key):
            result=defaultdict(list)
            for doc,page,fields in records:
                for value in fields[key]:
                    result[value["value"]].extend(value["sources"])
            return result

        deliveries=facts("delivery_date")
        reports=facts("complaint_date")
        windows=facts("replacement_window_days")
        late=facts("rejection_reason").get("late",[])
        for key,name,values in (("delivery","Delivery dates",deliveries),
                                ("complaint","Possible complaint dates",reports),
                                ("window","Reporting windows in days",windows)):
            if len(values)>1:
                emit(key,"conflict",name+" differ: "+", ".join(sorted(values))+".",
                     [sources[0] for sources in values.values()])
        if len(deliveries)==len(reports)==1:
            start=date.fromisoformat(next(iter(deliveries)))
            report=date.fromisoformat(next(iter(reports)))
            delta=(report-start).days
            refs=next(iter(deliveries.values()))[:1]+next(iter(reports.values()))[:1]
            if delta<0:
                emit("chronology","review","The report predates delivery. Check the dates and event types.",refs)
            elif len(windows)==1:
                days=int(next(iter(windows)))
                rule=next(iter(windows.values()))
                refs+=rule[:1]+late[:1]
                anchors={bool(re.search(r"\bafter delivery\b",r["quote"],re.I)) for r in rule}
                if anchors!={True} or any(re.search(r"\b(except|unless|business|working)\b",r["quote"],re.I) for r in rule):
                    emit("timing","review","Verify the policy start date, exceptions and day-counting convention.",refs)
                else:
                    try:
                        end=start+timedelta(days=days)
                    except OverflowError:
                        emit("timing","review","Date outside the supported calendar.",refs)
                    else:
                        note=f"Report dated {report}, {delta} days after delivery. Inclusive deadline {end} under the {days}-day rule. "
                        if late and delta<=days:
                            emit("timing","conflict",note+"The late-reporting explanation conflicts with this timeline. Confirm the first report and policy version.",refs)
                        else:
                            emit("timing","review" if delta>days else "info",note+
                                 ("Check for earlier reports or exceptions." if delta>days else "The candidate date is within the window."),refs)
            else:
                emit("timing","review","A single reporting window is needed to calculate a deadline.",refs)
        else:
            emit("timing","review","Deadline withheld. Check missing or conflicting delivery and report dates.",
                 [v[0] for v in list(deliveries.values())+list(reports.values())])

        invoices=[]
        receipts=[]
        claims=[]
        for doc,page,fields in records:
            text=page["text"]
            is_invoice=bool(fields["invoice_id"]) or bool(re.search(r"^invoice total",text,re.I|re.M))
            is_receipt=bool(re.search(r"^(payment receipt|transaction receipt|payment confirmation)\b",text,re.I|re.M))
            for item in fields["amount"]:
                for source in item["sources"]:
                    line=source["quote"]
                    single=extract([{**doc,"pages":[{**page,"text":line}]}])
                    currencies=single["currency"]
                    if not currencies or is_invoice==is_receipt or re.search(r"\b(partial|instal+ment|split payment|refunded|pending|failed)\b",text,re.I):
                        emit("amount","review","Check payment type, currency or document role before comparing totals.",[source])
                        continue
                    target=invoices if is_invoice else receipts
                    target.append((currencies[0]["value"],Decimal(item["value"]),source))
            for line in text.splitlines():
                for sentence in re.split(r"(?<=[.!?])\s+",line.strip()):
                    m=CLAIM.search(sentence)
                    if m and len(sentence)<=300:
                        claims.append((m[1].lower(),ref(doc,page,sentence)))
        if invoices and receipts:
            values=lambda rows:{(currency,amount) for currency,amount,_ in rows}
            refs=[v[2] for v in invoices+receipts]
            if len(values(invoices))!=1 or len(values(receipts))!=1 or invoices[0][0]!=receipts[0][0]:
                emit("payment","review","Multiple amounts or different currencies. Reconcile payments manually.",refs)
            else:
                currency,total,_=invoices[0]
                paid=receipts[0][1]
                diff=abs(total-paid)
                emit("payment","conflict" if diff else "info",
                     f"Invoice {currency} {total:.2f}. Receipt {currency} {paid:.2f}. Difference {currency} {diff:.2f}. Verify taxes, adjustments and transaction identity.",refs)
        else:
            emit("payment","review","Need a comparable invoice and payment receipt.",[x[2] for x in invoices+receipts])
        if use_nli:
            for (topic,a),(other,b) in combinations(claims[:24],2):
                if topic!=other or a["document_id"]==b["document_id"] or a["quote"]==b["quote"]:
                    continue
                if pairs>=8:
                    model_status="Pair limit reached (8)"
                    break
                try:
                    result=classify(a["quote"],b["quote"])
                except (FileNotFoundError,ImportError):
                    model_status="Unavailable. Run python setup_nli.py."
                    break
                pairs+=1
                model_status="Completed"
                emit("nli","prediction",f"Model label: {result['label']}. Check whether the two decisions concern the same event or a later update.",[a,b],prediction=result)
    return dict(orders=sorted(groups),excluded=excluded,checks=checks,nli=model_status,
                generated_at=datetime.now(timezone.utc).isoformat(),document_count=len(docs))


@router.get("/audit")
def audit(case_id: UUID,nli: bool=False,user=Depends(identity)):
    with connect() as conn:
        check_owner(conn,case_id,user)
        docs=conn.execute("SELECT id,filename,pages FROM evidence WHERE case_id=%s ORDER BY created_at,id",(case_id,)).fetchall()
    return dict(case_id=str(case_id),**analyze(docs,nli))
