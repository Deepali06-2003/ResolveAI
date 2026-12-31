"""Offline paired evaluation of ResolveAI on labeled fictional cases."""
import argparse
import hashlib
import json
import platform
import statistics
import time
from pathlib import Path
from html import escape
from importlib.metadata import version
from backend.embeddings import encoder, MODEL
from backend.hybrid import rank, answer, Ask

ROOT=Path(__file__).parent
DATA=ROOT/"benchmark_cases.json"


def metrics(ids,gold):
    relevant=set(gold)
    if not relevant:
        return {}
    if len(ids)!=len(set(ids)) or not relevant.issubset(ids) or len(ids)<3:
        raise ValueError("Expected a complete ranking with unique passage IDs")
    out={"MRR":1/(1+min(ids.index(i) for i in relevant))}
    for k in (1,3):
        hits=len(relevant.intersection(ids[:k]))
        out[f"P@{k}"]=hits/k
        out[f"R@{k}"]=hits/len(relevant)
    return out


def correct(result,gold,values):
    expected="insufficient" if not values else "conflict" if len(values)>1 else "supported"
    sources=result["validation"]["sources"]
    return (result["status"]==expected and sorted(s["value"] for s in sources)==sorted(values)
            and all(s["filename"] in gold for s in sources))


def search(model,q,records,vectors,hybrid):
    similarities=vectors @ model.encode([q])[0]
    rows=sorted([dict(r,similarity=float(score)) for r,score in zip(records,similarities)],
                key=lambda r:-r["similarity"])
    return rank(q,rows) if hybrid else rows


def evaluate(repeats=5):
    model=encoder()
    model.encode(["Warm up"])
    data=DATA.read_bytes()
    records=[]
    drafts=[]
    for case in json.loads(data):
        docs=[dict(document_id=k,filename=k,text=v,page=1,method="fixture",chunk=1)
              for k,v in case["passages"].items()]
        matrix=model.encode([r["text"] for r in docs])
        for i,(q,gold,values) in enumerate(case["questions"]):
            if bool(gold)!=bool(values):
                raise ValueError(q)
            row=dict(case=case["case"],question=q,gold=gold,expected=values)
            ask=Ask(query=q)
            for n in range(repeats):
                for hybrid in ((False,True) if (i+n)%2==0 else (True,False)):
                    name="hybrid" if hybrid else "dense"
                    start=time.perf_counter_ns()
                    ranked=search(model,q,docs,matrix,hybrid)
                    middle=time.perf_counter_ns()
                    if hybrid:
                        result=answer(ask,ranked)
                        end=time.perf_counter_ns()
                        row.setdefault("response_ms",[]).append((end-start)/1e6)
                    ids=[r["filename"] for r in ranked]
                    if name not in row:
                        row[name]=dict(ids=ids,metrics=metrics(ids,gold),ms=[])
                    if row[name]["ids"]!=ids:
                        raise RuntimeError("Unstable ranking")
                    row[name]["ms"].append((middle-start)/1e6)
            row.update(correct=correct(result,gold,values),status=result["status"],answer=result["answer"])
            records.append(row)
        for idx,claim,truth in case["drafts"]:
            q=case["questions"][idx][0]
            result=answer(Ask(query=q,candidate=claim),search(model,q,docs,matrix,True))
            verdict=result["validation"]["verdict"]
            drafts.append(dict(case=case["case"],question=q,draft=claim,supported=truth,
                               verdict=verdict,passed=verdict=="matched"))
    return dict(model=MODEL,system=platform.system()+" "+platform.machine(),python=platform.python_version(),
                onnx=version("onnxruntime"),dataset_sha256=hashlib.sha256(data).hexdigest(),
                repeats=repeats,questions=records,drafts=drafts,summary=summarize(records,drafts))


def latency(samples):
    return dict(median_ms=statistics.median(samples),p95_ms=sorted(samples)[(95*len(samples)-1)//100])


def summarize(rows,drafts):
    out={}
    for name in ("dense","hybrid"):
        valid=[r[name]["metrics"] for r in rows if r["gold"]]
        out[name]={key:statistics.mean(m[key] for m in valid) for key in valid[0]}
        out[name].update(latency([ms for r in rows for ms in r[name]["ms"]]))
    out["response"]=latency([ms for r in rows for ms in r["response_ms"]])
    def score(flags):
        return [sum(flags),len(flags)]
    out["answers"]=score([r["correct"] for r in rows])
    out["abstentions"]=score([r["correct"] for r in rows if not r["gold"]])
    out["conflicts"]=score([r["correct"] for r in rows if len(r["expected"])>1])
    out["unsupported_blocked"]=score([not d["passed"] for d in drafts if not d["supported"]])
    out["supported_accepted"]=score([d["passed"] for d in drafts if d["supported"]])
    return out


def report(run):
    s=run["summary"]
    def table(headers,rows):
        return '<div><table><thead><tr>'+''.join('<th>'+escape(h)+'</th>' for h in headers)+'</tr></thead><tbody>'+''.join(
            '<tr>'+''.join('<td>'+escape(str(v))+'</td>' for v in row)+'</tr>' for row in rows)+'</tbody></table></div>'
    html="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>ResolveAI | Evaluation</title><style>
body{margin:0 auto;padding:4vw;max-width:1080px;background:#f6f8f5;color:#163831;font:16px/1.55 system-ui}
header{background:#103c36;color:white;padding:30px;border-radius:18px}small{font-weight:bold;letter-spacing:2px;color:#98e6c4}
h1{font:normal clamp(30px,5vw,54px) Georgia;margin:12px 0}h2{margin:32px 0 8px}
div{overflow:auto}table{background:white;border-collapse:collapse;width:100%;font-size:14px}
th,td{text-align:left;padding:12px;border-bottom:1px solid #dce6e1}th{background:#dfeee8}
summary{cursor:pointer;padding:16px 0;font-weight:700}button{padding:9px 18px;border-radius:18px;background:#d7f6e5;border:0;cursor:pointer}
@media print{button{display:none}tr{break-inside:avoid}}
</style><header><small>RESOLVEAI / PHASE 12</small><h1>Evidence retrieval benchmark</h1>
<p>Three fictional cases · 24 passages · 31 questions · 20 draft checks</p>
<button onclick="window.print()">Print summary</button></header>"""
    keys=["P@1","R@1","P@3","R@3","MRR"]
    html+='<h2>Retrieval quality</h2><p>25 questions with relevant passages. Higher is better. Each case has eight passages.</p>'
    html+=table(["Ranker",*keys,"Median ms","p95 ms"],[[name.title(),*[f"{s[name][k]:.3f}" for k in keys+["median_ms","p95_ms"]]] for name in ("dense","hybrid")])
    html+='<p>P measures the share of returned passages that are relevant. R measures the share of relevant passages found. MRR rewards an early first hit. With one relevant passage, perfect recall at three gives precision of 0.333.</p>'
    html+='<h2>Answer and draft checks</h2>'
    html+=table(["Check","Count","Rate"],[[title,f"{a} / {b}",f"{a/b:.1%}"] for k,title in
         [("answers","Correct answers including abstentions"),("abstentions","Correct abstentions"),("conflicts","Conflicts identified with both values"),("unsupported_blocked","Unsupported drafts blocked"),("supported_accepted","Supported drafts accepted")] for a,b in [s[k]]])
    html+=f"""<p>Warm hybrid response time including extraction and checks was {s['response']['median_ms']:.2f} ms median and {s['response']['p95_ms']:.2f} ms p95. Each question ran {run['repeats']} times. CPU timings exclude database, OCR, network, indexing and LLM generation.</p>
<h2>Review errors</h2>"""
    errors=[[r['case'],r['question'],', '.join(r['expected']) or 'Abstain',r['answer']] for r in run['questions'] if not r['correct']]
    html+=table(["Case","Question","Expected","Observed"],errors) if errors else '<p>All structured answers matched this fixture.</p>'
    html+=table(["Draft","Expected","Observed"],[[d["draft"],"Accept" if d["supported"] else "Block",d["verdict"]] for d in run["drafts"] if d["passed"]!=d["supported"]])
    html+='<details><summary>Inspect all questions and top three results</summary>'+table(["Case","Question","Relevant","Dense","Hybrid","Answer check"],
       [[r["case"],r["question"],", ".join(r["gold"]) or "None",", ".join(r["dense"]["ids"][:3]),", ".join(r["hybrid"]["ids"][:3]),"Pass" if r["correct"] else "Review"] for r in run["questions"]])+'</details>'
    html+='<details><summary>Inspect draft decisions</summary>'+table(["Case","Draft","Supported","Decision"],[[d["case"],d["draft"],d["supported"],d["verdict"]] for d in run["drafts"]])+'</details>'
    return html+'<p>Small synthetic regression set. Results do not estimate performance on customer cases.</p><p>'+escape(run["model"]+' · '+run["system"]+' · ONNX Runtime '+run["onnx"])+'</p></html>'


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,default=ROOT/"results")
    parser.add_argument("--repeats",type=int,choices=range(1,21),default=5)
    args=parser.parse_args()
    run=evaluate(args.repeats)
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/"metrics.json").write_text(json.dumps(run,indent=2),encoding="utf8")
    (args.out/"report.html").write_text(report(run),encoding="utf8")
    print(json.dumps(run["summary"],indent=2))
    print(args.out/"report.html")
