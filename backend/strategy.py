"""Explainable next steps for one order. No external actions."""
GOALS={
    "damage":("replacement","Ask about replacement","Ask for replacement instructions and whether the item must be returned."),
    "refund":("refund","Request a refund review","Ask the seller to confirm refund eligibility, amount and processing time."),
    "billing":("review","Request an itemized review","Ask for a breakdown of charges, taxes and adjustments."),
    "delivery":("delivery","Request a delivery trace","Ask the carrier or seller to confirm the last scan and delivery location."),
    "general":("review","Request a written decision","Ask the seller to explain the decision and available options.")
}


def compare(state):
    check=state["checklist"]
    remedy,title,step=GOALS[check["category"]]
    items=sorted(check["items"],key=lambda i:i["weight"]-i["points"],reverse=True)
    gaps=[i for i in items if i["status"]!="present"]
    issues=[i for i in state["audit"]["checks"] if i["status"]=="conflict" or
            i.get("prediction",{}).get("label")=="contradiction"]
    uncertain=state["retrieval"]["status"] in ("conflict","insufficient")
    sources=[]
    def add(src):
        if src and not any((s["document_id"],s["page"])==(src["document_id"],src["page"]) for s in sources):
            sources.append({k:src[k] for k in ("document_id","page","filename")})
    for issue in issues:
        for src in issue["sources"]:
            add(src)
    for row in state["retrieval"]["results"][:2]:
        add(row)
    for item in items:
        for hit in item["sources"][:1]:
            add(hit["source"])
    reply=state["request"].get("reply","unknown")
    if not state["verified"]:
        reason="Source matching failed. Return the review and check the originals."
    elif issues:
        reason=issues[0]["message"]
    elif uncertain:
        reason=("The cited records give different answers." if state["retrieval"]["status"]=="conflict"
                else "The uploaded records do not answer the review question.")
    else:
        reason=""
    options=[]
    def option(key,label,why,action,cost,request="review",enabled=True):
        options.append(dict(key=key,title=label,reason=why,action=action,tradeoff=cost,
                            remedy=request,enabled=enabled and state["verified"]))
    if reason:
        option("verify","Verify the records",reason,"Compare the original pages and request clarification in writing.",
               "A clarification may require another exchange.")
    if gaps:
        option("collect","Complete the evidence",f"{len(gaps)} checklist items need attention. Start with {gaps[0]['label'].lower()}.",
               gaps[0]["action"],"Gathering documents can delay the request.")
    if reply=="waiting":
        option("wait","Track the promised reply","You marked the reply as pending.",
               "Save the ticket and check the response date before following up.","The seller may miss the promised date.")
    if reply in ("declined","overdue"):
        option("escalate","Request a senior review",
               "You marked the response as declined." if reply=="declined" else "You marked the promised reply as overdue.",
               "Include the earlier request, its date and the response history. Ask for a named reviewer.",
               "A second review may take longer.",remedy,not reason and not gaps)
    option("request",title,f"The current checklist covers {check['title'].lower()}.",step,
           "The seller may request more evidence." if gaps else "The seller must still confirm the outcome.",remedy,not reason)
    if not reason:
        option("clarify","Ask for clarification","Use this if the relevant policy is unclear.",
               "Ask which policy applies and request a written explanation.","This leaves the remedy undecided.")
    return dict(recommended=options[0]["key"],options=options,sources=sources[:5],
                reply=reply,follow_up=[
        ["After contact","Save the sent message, ticket number and any promised response date."],
        ["If approved","Confirm the details in writing and track completion before closing the case."],
        ["If refused","Save the stated reason, upload the response and rerun the review with Declined selected."],
        ["If no reply","Check the promised date first. Once overdue, record the contact history and rerun with Overdue selected."]])
