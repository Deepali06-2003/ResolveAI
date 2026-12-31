"""Conservative claim checks against one question field, never a truth score."""
import re
from .entities import parse_date


def normalize(text):
    return " ".join(text.split()).casefold().removesuffix(".")


def allowed(field, value, quote):
    """Only whole claims with the meaning of the extracted field are allowed."""
    forms={normalize(quote)}
    if field=="amount":
        for label in ("amount paid","total paid","invoice total","grand total","total","amount"):
            if not re.match(r"^"+label+r"\b",quote,re.I):
                continue
            for sep in (": "," is "," was "):
                forms.add(label+sep+normalize(value))
            if label.endswith("paid"):
                for prefix in ("you paid ","i paid "):
                    forms.update({prefix+normalize(value),prefix+value.split()[-1]})
            break
    elif field in ("delivery_date","complaint_date"):
        prefix="delivered" if field=="delivery_date" else "reported"
        for date in re.findall(r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2} [a-z]{3,9} \d{4})\b",normalize(quote))+[value]:
            if parse_date(date)==value:
                forms.update({prefix+" on "+date,prefix+": "+date})
    elif field in ("order_id","invoice_id","product","replacement_window_days"):
        label={"order_id":"order","invoice_id":"invoice","product":"product",
               "replacement_window_days":"reporting window"}[field]
        forms.add(label+": "+normalize(value))
    return forms


def evaluate(field,matches,draft="",quotes=None):
    report=dict(field=field,verdict="insufficient",claims=[],sources=[])
    if not matches:
        report["reason"]="No matching field found. Request evidence that answers this question."
        return report
    for row,_,value,quote in matches:
        report["sources"].append(dict(filename=row["filename"],page=row["page"],quote=quote,value=value))
    if len(matches)>1:
        report.update(verdict="conflict",reason="Different values found. Compare sources before choosing one.")
        return report
    row,_,value,quote=matches[0]
    report.update(verdict="extracted",reason="One distinct value found in the matching passages.")
    if not draft:
        return report
    cited=quotes is None or any(r==row and quote in t.splitlines() for r,t in quotes)
    forms=allowed(field,value,quote)
    for i,claim in enumerate(re.split(r"(?<=[.!?])\s+|[;\n]+",draft.strip()),1):
        if not claim.strip():
            continue
        ok=cited and normalize(claim) in forms
        reason=("Matches the cited field." if ok else
                "The model did not cite the complete supporting line." if not cited else
                "Wording or value cannot be verified for this field.")
        report["claims"].append(dict(number=i,passed=ok,reason=reason))
    passed=bool(report["claims"]) and all(c["passed"] for c in report["claims"])
    report.update(verdict="matched" if passed else "withheld",
                  reason="All claims matched the source." if passed else "Draft withheld. Showing the extracted value.")
    return report
