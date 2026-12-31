from datetime import date, timedelta
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field



class Case(BaseModel):
    delivery: date | None = None
    complaint: date | None = None
    days: int | None = Field(default=None, ge=1, le=365, strict=True)
    reason: Literal["late", "other", "unknown"] = "unknown"
    count_delivery: bool = False


def review(case: Case):
    missing = [key for key in ("delivery", "complaint", "days") if getattr(case, key) is None]
    if missing:
        return dict(status="Missing evidence", detail="Provide " + ", ".join(missing))
    elapsed = (case.complaint - case.delivery).days
    if elapsed < 0:
        return dict(status="Check dates", detail="The first complaint precedes delivery.")
    limit = case.days - int(case.count_delivery)
    try:
        deadline = case.delivery + timedelta(days=limit)
    except OverflowError:
        return dict(status="Check dates", detail="Deadline exceeds supported calendar.")
    on_time = elapsed <= limit
    if case.reason != "late":
        status = "Rejection reason needs review"
    elif on_time:
        status = "Possible contradiction"
    else:
        status = "Dates support late reporting"
    timing = "within" if on_time else "outside"
    detail = (f"The complaint [B] was filed {elapsed} calendar day(s) after delivery [A], "
              f"{timing} the entered window [C]. The last reporting date was {deadline}.")
    draft = ""
    if status == "Possible contradiction":
        draft = (f"Please review the late-reporting decision [D]. Delivery was recorded on "
                 f"{case.delivery} [A] and my first report on {case.complaint} [B]. "
                 f"Under my reading of the {case.days}-day policy [C], the deadline was "
                 f"{deadline}. Could you confirm the applicable policy and reconsider the decision?")
    return dict(status=status, detail=detail, deadline=deadline, elapsed=elapsed, draft=draft)
