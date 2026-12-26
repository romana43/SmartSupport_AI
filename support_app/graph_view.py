"""Visualize the compiled LangGraph, not a separately maintained workflow."""
import json
from collections import Counter
from .agents import ROUTES

NODE_VIEW = {
    "__start__": ("START", "#E2E8F0", "#475569"),
    "supervisor": ("Supervisor\nInspect state and choose next route", "#1D4ED8", "#1D4ED8"),
    "order_agent": ("Order Agent\nVerify stored order", "#EFF6FF", "#60A5FA"),
    "policy_agent": ("Policy Agent\nEvaluate eligibility", "#EFF6FF", "#60A5FA"),
    "resolution_agent": ("Resolution Agent\nChoose resolution", "#EFF6FF", "#60A5FA"),
    "customer_choice": ("Customer Choice\nPause for preference", "#FFF7ED", "#F59E0B"),
    "human_approval": ("Human Approval\nPause before refund", "#FFF7ED", "#F59E0B"),
    "refund_tool": ("Refund Tool\nApproved and eligible only", "#ECFDF5", "#10B981"),
    "communication_agent": ("Communication Agent\nRecord customer response", "#EFF6FF", "#60A5FA"),
    "finish": ("Finish\nMark workflow completed", "#F1F5F9", "#94A3B8"),
    "__end__": ("END", "#E2E8F0", "#475569"),
}

def checkpoint_trace(history):
    """Extract recorded supervisor decisions and worker completion from saved checkpoints.

    LangGraph returns snapshots newest first. The supervisor increments steps and
    persists route before dispatch; the subsequent checkpoint shows the worker
    returning to supervisor (or Finish reaching END). No complaint text is parsed.
    """
    history=list(history)
    decisions={}
    if not history:
        return {"decisions":[], "next":[], "interrupted":[], "complete":False, "started":False}
    for snapshot in reversed(history):
        values=snapshot.values
        step,route=values.get("steps"),values.get("route")
        if not isinstance(step,int) or step<1 or route not in ROUTES:
            continue
        if route in snapshot.next:
            decisions.setdefault(step,{"step":step,"route":route,"status":"Selected"})
        if step in decisions and decisions[step]["route"]==route:
            if (route!="finish" and "supervisor" in snapshot.next) or (
                route=="finish" and values.get("status")=="completed" and not snapshot.next
            ):
                decisions[step]["status"]="Completed"
    latest=history[0]
    next_nodes=list(latest.next)
    interrupted=[t.name for t in latest.tasks if t.interrupts]
    errors=[t.name for t in latest.tasks if t.error]
    for item in decisions.values():
        if item["status"]=="Completed":
            continue
        route=item["route"]
        if route in interrupted:
            item["status"]="Awaiting decision"
        elif route in errors:
            item["status"]="Stopped"
        elif route in next_nodes:
            item["status"]="Pending execution"
    return {"decisions":[decisions[n] for n in sorted(decisions)],"next":next_nodes,
            "interrupted":interrupted,"complete":latest.values.get("status")=="completed" and not next_nodes,
            "started":bool(latest.values.get("thread_id"))}

def graph_dot(graph,trace=None):
    """Use actual nodes, conditional edges and return edges from get_graph()."""
    q=json.dumps
    lines=[
        'digraph SmartSupport {',
        'graph [rankdir=LR, bgcolor="transparent", pad="0.20", nodesep="0.14", ranksep="1.10", splines=true, outputorder=edgesfirst];',
        'node [shape=box, style="rounded,filled", fontname="Arial", fontsize=12, fontcolor="#172B44", margin="0.16,0.10", penwidth=1.25];',
        'edge [arrowsize=0.66, penwidth=1.25];',
    ]
    # Presentation order follows verification, resolution, then communication.
    names=[n for n in NODE_VIEW if n in graph.nodes]
    names.extend(n for n in graph.nodes if n not in NODE_VIEW)
    done=Counter(d["route"] for d in trace["decisions"] if d["status"]=="Completed") if trace else Counter()
    selected=Counter(d["route"] for d in trace["decisions"]) if trace else Counter()
    pending=set(trace["next"]) | {d["route"] for d in trace["decisions"] if d["status"]!="Completed"} if trace else set()
    def node_status(n):
        if n in pending:
            label="Awaiting decision" if n in trace["interrupted"] else "Unfinished"
            return label,"#FFF7ED","#D97706"
        if n=="__start__" and trace["started"]:
            return "Started","#ECFDF5","#059669"
        if n=="__end__" and trace["complete"]:
            return "Reached","#ECFDF5","#059669"
        if n=="supervisor" and trace["decisions"]:
            count=len(trace["decisions"])
            return f"{count} recorded decisions","#ECFDF5","#059669"
        if done[n]:
            return "Completed"+(f" ({done[n]} visits)" if done[n]>1 else ""),"#ECFDF5","#059669"
        return ("Skipped" if trace["complete"] else "Not reached"),"#F1F5F9","#94A3B8"
    for n in names:
        label,bg,border=NODE_VIEW.get(n,(n.replace("_"," ").title(),"#F1F5F9","#94A3B8"))
        font="#FFFFFF" if n=="supervisor" else "#172B44"
        if trace is not None:
            status,bg,border=node_status(n)
            label=label.split("\n",1)[0]+"\n"+status
            font="#172B44"
        shape="oval" if n in ("__start__","__end__") else "box"
        lines.append(f'{q(n)} [label={q(label)}, fillcolor="{bg}", color="{border}", fontcolor="{font}", shape={shape}];')
    workers=[n for n in names if n not in ("__start__","supervisor","__end__")]
    if workers:
        lines.append("{rank=same; "+"; ".join(q(n) for n in workers)+";}")
    order={n:i for i,n in enumerate(names)}
    for edge in sorted(graph.edges,key=lambda e:(not e.conditional,order.get(e.source,99),order.get(e.target,99))):
        if trace is not None:
            if edge.conditional:
                color="#D97706" if edge.target in pending else "#059669" if selected[edge.target] else "#CBD5E1"
            elif edge.target=="supervisor" and edge.source!="__start__":
                color="#059669" if done[edge.source] else "#CBD5E1"
            elif edge.source=="__start__":
                color="#059669" if trace["started"] else "#CBD5E1"
            elif edge.target=="__end__":
                color="#059669" if trace["complete"] else "#CBD5E1"
            else:
                color="#CBD5E1"
            style="dashed" if edge.conditional else "solid"
            attrs=f'style={style}, color="{color}"'
            if edge.target=="supervisor" and edge.source!="__start__":
                attrs+=", constraint=false"
        elif edge.conditional:
            attrs='style=dashed, color="#2563EB"'
        elif edge.target=="supervisor" and edge.source!="__start__":
            attrs='style=solid, color="#94A3B8", constraint=false'
        else:
            attrs='style=solid, color="#475569"'
        lines.append(f'{q(edge.source)} -> {q(edge.target)} [{attrs}];')
    return "\n".join(lines+["}"])
