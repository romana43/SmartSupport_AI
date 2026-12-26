"""Actual LangGraph graph with two interrupt types and separate guarded critical tool."""
from langgraph.graph import START, END, StateGraph
from langgraph.types import interrupt
from .state import SupportState, log
from .agents import ROUTES, make_supervisor, make_order_agent, policy_agent, resolution_agent, make_communication_agent
from .store import make_tools
from .validation import verify_claim, blocked
from .policy import evaluate

def customer_choice(s):
    # No side effects before the interrupt. LangGraph replays this node on resume.
    answer=interrupt({"kind":"customer_choice","instruction":"Simulate the customer's selection of an eligible remedy.",
                      "options":s["policy"]["options"]+["cancel"]})
    value=answer.get("choice") if isinstance(answer,dict) else None
    if value not in s["policy"]["options"]+["cancel"]:
        raise ValueError("Invalid customer choice")
    return {"choice":value,"status":"running","events":log("Customer",f"Selected {value}.")}

def human_approval(s):
    validation=verify_claim(s,s.get("order"))
    if blocked(validation):
        return blocked_refund(s,validation)
    if not s["policy"]["refund_eligible"]: raise PermissionError("Cannot request ineligible refund")
    order=s["order"]
    answer=interrupt({"kind":"human_approval","instruction":"Review this exact simulated refund.",
                      "order_id":order["order_id"],"product":order["product"],
                      "amount_pkr":order["amount_pkr"],"policy_reason":s["policy"]["reason"]})
    decision=answer.get("decision") if isinstance(answer,dict) else None
    if decision=="approve":
        return {"approval":"approved","status":"running","events":log("Human Reviewer","Approved exact simulated refund.")}
    if decision=="reject":
        reason=answer.get("reason","")
        if not isinstance(reason,str) or not reason.strip(): raise ValueError("Rejection requires a reason")
        return {"approval":"rejected","rejection_reason":reason.strip(),"outcome":"rejected","status":"running",
                "events":log("Human Reviewer",f"Rejected: {reason.strip()}")}
    raise ValueError("Unknown approval decision")

def blocked_refund(s,validation):
    policy=evaluate(s.get("order"),s["intent"]["complaint_type"],s["complaint_date"],validation=validation)
    return {"validation":validation,"policy":policy,"resolution":{"action":"details","explanation":validation["reason"]},
            "outcome":"information_required","status":"running","events":log("Validation",validation["reason"]+" Refund not executed.")}

def finish(s):
    if not s.get("outcome"): raise RuntimeError("Workflow cannot finish without a disposition")
    return {"status":"completed","events":log("Workflow",f"Completed: {s['outcome']}.")}

def build_graph(saver, store, client):
    lookup, refund, email=make_tools(store)
    def refund_node(s):
        validation=verify_claim(s,s.get("order"))
        if blocked(validation):
            return blocked_refund(s,validation)
        # Additional graph-level guard. LLM has no direct access to this tool.
        if not (s.get("approval")=="approved" and s["policy"]["refund_eligible"] and s["resolution"]["action"]=="refund"):
            raise PermissionError("Refund blocked: missing authorization or eligibility")
        o=s["order"]
        receipt=refund.invoke({"thread_id":s["thread_id"],"order_id":o["order_id"],"amount_pkr":o["amount_pkr"],
                              "approved":True,"eligible":True})
        return {"receipt":receipt,"outcome":"refunded","events":log("Refund Tool",f"Simulated PKR {o['amount_pkr']:,}; receipt {receipt}.")}
    builder=StateGraph(SupportState)
    nodes={"supervisor":make_supervisor(client),"order_agent":make_order_agent(lookup),"policy_agent":policy_agent,
           "resolution_agent":resolution_agent,"communication_agent":make_communication_agent(client,email),
           "customer_choice":customer_choice,"human_approval":human_approval,"refund_tool":refund_node,"finish":finish}
    for name,fn in nodes.items(): builder.add_node(name,fn)
    builder.add_edge(START,"supervisor")
    builder.add_conditional_edges("supervisor",lambda s:s["route"],{r:r for r in ROUTES})
    for name in ROUTES:
        if name!="finish": builder.add_edge(name,"supervisor")
    builder.add_edge("finish",END)
    return builder.compile(checkpointer=saver)
