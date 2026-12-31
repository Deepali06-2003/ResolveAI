"""Rule-based entity recognition for English order and complaint records."""
from datetime import datetime, date
import re

FIELDS = ("invoice_id","order_id","product","amount","currency","delivery_date",
          "complaint_date","replacement_window_days","rejection_reason")
DATE = r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}\s+[a-zA-Z]{3,9}\s+\d{4})\b"
MONEY = r"(INR|USD|EUR|₹|\$|€|Rs\.?)\s*(\d[\d,]*(?:\.\d{1,2})?)(?![\d,.])"


def parse_date(raw):
    for fmt in ("%Y-%m-%d","%d %B %Y","%d %b %Y"):
        try:
            return datetime.strptime(raw,fmt).date().isoformat()
        except ValueError:
            pass


def normalize(key,value):
    value=value.strip()
    if not value or len(value)>160 or not value.isprintable():
        raise ValueError
    if key.endswith("_date"):
        value=date.fromisoformat(value).isoformat()
    elif key=="replacement_window_days":
        if not value.isdecimal() or not 1<=int(value)<=365:
            raise ValueError
        value=str(int(value))
    elif key=="amount" and not re.fullmatch(r"[0-9]{1,14}(?:\.[0-9]{1,2})?",value):
        raise ValueError
    elif key=="currency":
        value=value.upper()
        if not re.fullmatch("[A-Z]{3}",value):
            raise ValueError
    elif key=="rejection_reason" and value not in ("late","other","unknown"):
        raise ValueError
    return value


def extract(documents):
    fields={k:{} for k in FIELDS}
    for doc in documents:
        for page in doc["pages"]:
            lines=[x.strip() for x in page["text"].splitlines() if x.strip()]
            for index,line in enumerate(lines):
                def add(key,value,context=line):
                    if not value:
                        return
                    try:
                        value=normalize(key,value)
                    except ValueError:
                        return
                    source=dict(document_id=str(doc["id"]),filename=doc["filename"],
                                page=page["number"],method=page["method"],quote=context[:400])
                    fields[key].setdefault(value,[]).append(source)

                match=re.match(r"^(invoice|order)\b\s*(?:(?:id|number|no\.?)\s*)?[:#-]?\s*([a-z0-9_-]*\d[a-z0-9_-]*)(?:\s*/\s*(.+))?",line,re.I)
                if match:
                    add(match[1].lower()+"_id",match[2])
                    if match[1].lower()=="order":
                        add("product",match[3])
                product=re.match(r"(?:product|item)(?: name)?\s*:\s*(.+)",line,re.I)
                if product:
                    add("product",product[1])
                money=re.search(r"^(?:amount paid|total paid|grand total|invoice total|total|amount)\s*[:=-]?\s*"+MONEY,line,re.I)
                if money and re.fullmatch(r"(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})(?:\.\d{1,2})?",money[2]):
                    add("amount",money[2].replace(",",""))
                    symbol=money[1].upper().rstrip(".")
                    add("currency",{"₹":"INR","RS":"INR","€":"EUR","$":None}.get(symbol,symbol))
                for dt in re.finditer(DATE,line,re.I):
                    prefix=line[:dt.start()].lower()
                    if re.search(r"\b(delivered|delivery date|date of delivery)(?: on)?\s*[:\-]?\s*$",prefix):
                        add("delivery_date",parse_date(dt[0]))
                    elif re.search(r"(complaint date|complaint filed|reported|first report|complaint raised)(?: on)?\s*[:\-]?\s*$",prefix):
                        add("complaint_date",parse_date(dt[0]))
                    elif dt[0]==line and index+1<len(lines) and re.match(r"customer\s*:",lines[index+1],re.I):
                        add("complaint_date",parse_date(line),line+"\n"+lines[index+1])
                window=re.search(r"\b(?:report damage within|report within|replacement window|reporting window|replacement within)\s*[:\-]?\s*(\d{1,3})\s+(?:calendar )?days?\b",line,re.I)
                if window:
                    add("replacement_window_days",window[1])
                if re.search(r"\b(?:report filed late|late reporting|reported too late|outside the reporting window)\b",line,re.I) and not re.search(r"\b(?:not|never|no)\b",line,re.I):
                    add("rejection_reason","late")
    return {k:[dict(value=v,sources=s) for v,s in groups.items()] for k,groups in fields.items()}
