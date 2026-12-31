"""Build the standalone walkthrough using only the checked-in synthetic examples."""
import base64
from datetime import date
import json
from pathlib import Path
from backend.rules import Case, review

root=Path(__file__).resolve().parent
def encoded(path):
    return base64.b64encode((root/path).read_bytes()).decode('ascii')

def build():
    results=[[review(Case(delivery=date(2026,12,10),complaint=date(2026,12,d),
                          days=7,count_delivery=bool(c),reason='late')) for d in range(10,23)] for c in range(2)]
    shots=[[title,text,"data:image/png;base64,"+encoded("docs/images/"+file+".png")] for file,title,text in [
        ("strategies","Review options","The planner flags a conflict even with a complete checklist. The reviewer selects the next step."),
        ("overview","Case overview","Five fictional cases illustrate the filters for timing findings and attached evidence."),
        ("performance","Performance","The warranty question returns a passage without a supported answer. The dashboard records the gap.")]]
    html=(root/'demo/template.html').read_text()
    for key,value in dict(data=json.dumps(results,default=str),shots=json.dumps(shots),pdf=encoded('docs/example-report.pdf')).items():
        html=html.replace('{{'+key+'}}',value)
    return html

if __name__=='__main__':
    (root/'demo/index.html').write_text(build(),encoding='utf-8')
